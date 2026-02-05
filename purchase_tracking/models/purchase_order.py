from odoo import api, fields, models
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Template selection (validated on confirmation)
    tracking_template_id = fields.Many2one(
        'project.project',
        string='Tracking Template',
        domain="[('is_purchase_tracking_template', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        copy=True,
        readonly=False,
        help='Select a project template for tracking this purchase order.',
    )

    # Link to created tracking project
    tracking_project_id = fields.Many2one(
        'project.project',
        string='Tracking Project',
        readonly=True,
        copy=False,
        index=True,
    )

    # Current Stage - computed based on first stage with incomplete tasks
    tracking_stage_id = fields.Many2one(
        'project.task.type',
        string='Current Stage',
        compute='_compute_tracking_stage_id',
        store=True,
        tracking=True,
        help='The current active stage (first stage with incomplete tasks).',
    )

    # View Stage - user-selectable for browsing tasks (doesn't affect progress)
    view_stage_id = fields.Many2one(
        'project.task.type',
        string='View Stage',
        domain="[('id', 'in', tracking_stage_ids)]",
        help='Select a stage to view its tasks. Does not affect the current stage progress.',
    )

    # Computed: All tasks complete?
    all_tracking_tasks_complete = fields.Boolean(
        string='All Tasks Complete',
        compute='_compute_tracking_tasks_complete',
        store=True,
    )

    # Computed: Can receive products?
    can_receive_products = fields.Boolean(
        string='Can Receive Products',
        compute='_compute_can_receive_products',
    )

    # Related: Tracking tasks (all) - readonly=False allows writes through the relation
    tracking_task_ids = fields.One2many(
        related='tracking_project_id.task_ids',
        string='All Tracking Tasks',
        readonly=False,
    )

    # Computed field for viewed stage tasks with inverse for writability
    current_stage_task_ids = fields.One2many(
        'project.task',
        compute='_compute_current_stage_task_ids',
        inverse='_inverse_current_stage_task_ids',
        string='Current Stage Tasks',
    )

    # Related: Tracking stages (for status bar)
    tracking_stage_ids = fields.Many2many(
        related='tracking_project_id.type_ids',
        string='Tracking Stages',
    )

    # ===== Part 2: Approval Workflow Fields =====
    
    # Approval requests for this PO
    approval_ids = fields.One2many(
        'purchase.tracking.approval',
        'purchase_order_id',
        string='Approval Requests',
    )
    
    # Computed: Is there a pending approval?
    approval_pending = fields.Boolean(
        string='Approval Pending',
        compute='_compute_approval_status',
        store=True,
    )
    
    # Computed: Can request approval for current stage?
    can_request_approval = fields.Boolean(
        string='Can Request Approval',
        compute='_compute_approval_status',
        store=True,
    )
    
    # Current pending approval (if any)
    pending_approval_id = fields.Many2one(
        'purchase.tracking.approval',
        string='Pending Approval',
        compute='_compute_approval_status',
        store=True,
    )
    
    # Computed: Current stage tasks complete?
    current_stage_tasks_complete = fields.Boolean(
        compute='_compute_stage_tasks_status',
        string="Current Stage Complete",
        help="True if all tasks in the current tracking stage are done.",
        store=True,
    )
    
    all_tracking_tasks_complete = fields.Boolean(
        compute='_compute_tracking_tasks_complete',
        string="All Tasks Complete",
        store=True,
    )
    
    can_receive_products = fields.Boolean(
        compute='_compute_can_receive_products',
        string="Ready to Receive",
    )
    
    is_project_archived = fields.Boolean(
        compute='_compute_is_project_archived',
        string="Project Archived",
    )
    
    @api.depends('tracking_project_id', 'tracking_project_id.active')
    def _compute_is_project_archived(self):
        for po in self:
            # Access project ignoring active_test to check its real state
            project = po.with_context(active_test=False).tracking_project_id
            po.is_project_archived = bool(project) and not project.active

    @api.depends('tracking_project_id.task_ids.stage_id', 'tracking_stage_id')
    def _compute_stage_tasks_status(self):
        """Check if all tasks in the current stage are complete."""
        Task = self.env['project.task'].with_context(active_test=False)
        for po in self:
            project = po.with_context(active_test=False).tracking_project_id
            if not project or not po.tracking_stage_id:
                po.current_stage_tasks_complete = False
                continue
            
            # Get tasks in current stage
            stage_tasks = Task.search([
                ('project_id', '=', project.id),
                ('original_stage_id', '=', po.tracking_stage_id.id),
            ])
            
            if not stage_tasks:
                # No tasks in this stage means it's "complete" for task purposes
                po.current_stage_tasks_complete = True
            else:
                # All tasks must be Done or Cancelled
                po.current_stage_tasks_complete = all(
                    t.state in ('1_done', '1_canceled') for t in stage_tasks
                )

    @api.depends(
        'tracking_project_id',
        'tracking_project_id.type_ids',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.original_stage_id',
        'tracking_project_id.task_ids.state',
        'tracking_project_id.task_ids.active',
        'approval_ids',
        'approval_ids.state',
        'approval_ids.from_stage_id',
    )
    def _compute_tracking_stage_id(self):
        """Compute current stage as the first stage with incomplete tasks or pending approval."""
        Task = self.env['project.task'].with_context(active_test=False)
        for po in self:
            project = po.with_context(active_test=False).tracking_project_id
            if not project:
                po.tracking_stage_id = False
                continue
            
            stages = project.type_ids.sorted('sequence')
            current_stage = False
            
            for stage in stages:
                # 1. Check if tasks in this stage are complete
                stage_tasks = Task.search([
                    ('project_id', '=', project.id),
                    ('original_stage_id', '=', stage.id),
                ])
                
                # If tasks are incomplete, this is the current stage
                if stage_tasks and any(t.state not in ('1_done', '1_canceled') for t in stage_tasks):
                    current_stage = stage
                    break
                
                # 2. Tasks are complete (or empty stage). Check approval to advance.
                # (Only if there is a next stage to advance to)
                if stage != stages[-1]:
                    # Find approved approval for this stage
                    is_approved = po.approval_ids.filtered(
                        lambda a: a.from_stage_id == stage and a.state == 'approved'
                    )
                    
                    # If not approved, stay on this stage (waiting for approval)
                    if not is_approved:
                        current_stage = stage
                        break
            
            # If all stages processed (all approved/done) or no stages
            if not current_stage and stages:
                current_stage = stages[-1]
            
            po.tracking_stage_id = current_stage

    @api.depends(
        'view_stage_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.original_stage_id',
        'tracking_project_id.task_ids.state',
        'tracking_project_id.task_ids.active',
    )
    def _compute_current_stage_task_ids(self):
        """Filter tasks by the VIEW stage (user-selected for browsing).
        
        Uses view_stage_id to filter, falling back to tracking_stage_id if not set.
        """
        Task = self.env['project.task']
        for po in self:
            # Use view_stage_id if set, otherwise fall back to tracking_stage_id
            stage_to_view = po.view_stage_id or po.tracking_stage_id
            
            if stage_to_view and po.tracking_project_id:
                all_tasks = Task.search([
                    ('project_id', '=', po.tracking_project_id.id),
                    ('original_stage_id', '=', stage_to_view.id),
                ])
                po.current_stage_task_ids = all_tasks
            else:
                po.current_stage_task_ids = Task.browse()

    def _inverse_current_stage_task_ids(self):
        """Allow writes to tasks through the computed field."""
        # The inverse is a no-op because edits are made directly on task records
        # This method exists to make the field writable
        pass

    @api.depends(
        'tracking_project_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.state',
        'tracking_project_id.task_ids.active',
    )
    def _compute_tracking_tasks_complete(self):
        """Check if all tasks are Done or Cancelled.
        
        Includes archived tasks since Odoo 18 archives done tasks.
        """
        Task = self.env['project.task'].with_context(active_test=False)
        for po in self:
            if not po.tracking_project_id:
                po.all_tracking_tasks_complete = False
                continue

            # Get all tasks including archived ones
            tasks = Task.search([('project_id', '=', po.tracking_project_id.id)])
            if not tasks:
                # No tasks = nothing to complete
                po.all_tracking_tasks_complete = True
            else:
                # All tasks must be Done or Cancelled
                po.all_tracking_tasks_complete = all(
                    t.state in ('1_done', '1_canceled') for t in tasks
                )

    @api.depends('all_tracking_tasks_complete', 'tracking_project_id')
    def _compute_can_receive_products(self):
        """Can receive products only when all tracking tasks are complete."""
        for po in self:
            if not po.tracking_project_id:
                # No tracking project = normal PO flow (shouldn't happen with required template)
                po.can_receive_products = True
            else:
                po.can_receive_products = po.all_tracking_tasks_complete

    def button_confirm(self):
        """Override to validate template and duplicate project on PO confirmation."""
        for po in self:
            if not po.tracking_template_id:
                raise UserError("Please select a tracking template before confirming the order.")

            if not po.tracking_project_id:
                # Get template stages before copying
                template_stages = po.tracking_template_id.type_ids

                # Duplicate the template project
                new_project = po.tracking_template_id.copy({
                    'name': po.name,
                    'is_purchase_tracking_template': False,
                    'purchase_order_id': po.id,
                })
                po.tracking_project_id = new_project

                # Associate template stages with the new project
                # Stages are shared via Many2many, so add new project to each stage
                for stage in template_stages:
                    stage.write({'project_ids': [(4, new_project.id)]})

                # Assign all tasks to the PO requester and set original stage
                requester = po.user_id or self.env.user
                for task in new_project.task_ids:
                    task.write({
                        'user_ids': [(6, 0, [requester.id])],
                        'original_stage_id': task.stage_id.id,
                    })
                
                # Initialize view_stage_id to first stage for statusbar display
                if new_project.type_ids:
                    po.view_stage_id = new_project.type_ids.sorted('sequence')[0]

        return super().button_confirm()

    def button_cancel(self):
        """Mark tracking project as archived when PO is cancelled."""
        res = super().button_cancel()
        for po in self:
            if po.tracking_project_id:
                # Archive the project (keeps it but marks as inactive)
                po.tracking_project_id.active = False
        return res

    def action_view_tracking_project(self):
        """Action to open the tracking project."""
        self.ensure_one()
        if not self.tracking_project_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'name': 'Tracking Project',
            'res_model': 'project.project',
            'res_id': self.tracking_project_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    # ===== Part 2: Approval Workflow Methods =====

    @api.depends(
        'tracking_stage_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.original_stage_id',
        'tracking_project_id.task_ids.state',
        'tracking_project_id.task_ids.active',
    )
    def _compute_current_stage_tasks_complete(self):
        """Check if all tasks in the current stage are complete."""
        Task = self.env['project.task'].with_context(active_test=False)
        for po in self:
            if not po.tracking_project_id or not po.tracking_stage_id:
                po.current_stage_tasks_complete = False
                continue
            
            # Get tasks in current stage
            stage_tasks = Task.search([
                ('project_id', '=', po.tracking_project_id.id),
                ('original_stage_id', '=', po.tracking_stage_id.id),
            ])
            
            if not stage_tasks:
                po.current_stage_tasks_complete = True
            else:
                po.current_stage_tasks_complete = all(
                    t.state in ('1_done', '1_canceled') for t in stage_tasks
                )

    @api.depends(
        'approval_ids',
        'approval_ids.state',
        'current_stage_tasks_complete',
        'tracking_stage_id',
        'all_tracking_tasks_complete',
    )
    def _compute_approval_status(self):
        """Compute approval-related status fields."""
        for po in self:
            # Find pending approval for current stage
            pending = po.approval_ids.filtered(
                lambda a: a.state == 'pending' and a.from_stage_id == po.tracking_stage_id
            )
            
            po.pending_approval_id = pending[0] if pending else False
            po.approval_pending = bool(pending)
            
            # Can request approval if:
            # 1. Current stage tasks are complete
            # 2. No pending approval exists for current stage
            # 3. Not all tasks are complete (i.e., there's a next stage to go to)
            po.can_request_approval = (
                po.current_stage_tasks_complete and
                not po.approval_pending and
                not po.all_tracking_tasks_complete and
                bool(po.tracking_stage_id)
            )

    def action_request_approval(self):
        """Request manager approval to advance to the next stage."""
        self.ensure_one()
        
        if not self.current_stage_tasks_complete:
            raise UserError("Please complete all tasks in the current stage before requesting approval.")
        
        if self.approval_pending:
            raise UserError("An approval request is already pending for this stage.")
        
        if self.all_tracking_tasks_complete:
            raise UserError("All tasks are already complete. No approval needed.")
        
        # Find the next stage
        stages = self.tracking_project_id.type_ids.sorted('sequence')
        current_index = list(stages).index(self.tracking_stage_id)
        next_stage = stages[current_index + 1] if current_index + 1 < len(stages) else False
        
        # Create approval request
        approval = self.env['purchase.tracking.approval'].create({
            'purchase_order_id': self.id,
            'from_stage_id': self.tracking_stage_id.id,
            'to_stage_id': next_stage.id if next_stage else False,
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Approval Requested',
                'message': f'Approval request sent for stage "{self.tracking_stage_id.name}".',
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            }
        }

    def _advance_tracking_stage(self):
        """Advance to the next tracking stage after approval.
        
        Called by the approval record when approved.
        """
        self.ensure_one()
        
        if not self.pending_approval_id or self.pending_approval_id.state != 'approved':
            return
        
        # The stage advancement happens automatically through the computed field
        # when tasks move to the next stage. However, we may need to update view_stage_id
        # to reflect the new current stage.
        stages = self.tracking_project_id.type_ids.sorted('sequence')
        current_index = list(stages).index(self.tracking_stage_id)
        
        if current_index + 1 < len(stages):
            next_stage = stages[current_index + 1]
            self.view_stage_id = next_stage
        
        # Invalidate cache to recompute tracking_stage_id
        self.invalidate_recordset(['tracking_stage_id', 'current_stage_tasks_complete'])

    def action_reset_view_stage(self):
        """Reset the view stage to match the current actual tracking stage."""
        self.ensure_one()
        if self.tracking_stage_id:
            self.view_stage_id = self.tracking_stage_id
            return True

    def action_view_approval_history(self):
        """Open the approval history for this PO."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Approval History',
            'res_model': 'purchase.tracking.approval',
            'domain': [('purchase_order_id', '=', self.id)],
            'view_mode': 'list,form',
            'context': {'default_purchase_order_id': self.id},
        }

    def action_approve_stage(self):
        """Quick approve action for managers (calls pending approval's approve)."""
        self.ensure_one()
        if self.pending_approval_id:
            return self.pending_approval_id.action_approve()
        raise UserError("No pending approval to approve.")

    def action_reject_stage(self):
        """Quick reject action for managers (calls pending approval's reject)."""
        self.ensure_one()
        if self.pending_approval_id:
            return self.pending_approval_id.action_reject()
        raise UserError("No pending approval to reject.")

