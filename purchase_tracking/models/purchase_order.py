from odoo import api, fields, models
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Template selection (mandatory for RFQ)
    tracking_template_id = fields.Many2one(
        'project.project',
        string='Tracking Template',
        domain="[('is_purchase_tracking_template', '=', True), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
        required=True,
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

    # Selected Tracking Stage (Manual or Initialized)
    tracking_stage_id = fields.Many2one(
        'project.task.type',
        string='Current Stage',
        domain="[('project_ids', '=', tracking_project_id)]",
        tracking=True,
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

    # Computed field for current stage tasks with inverse for writability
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

    @api.depends(
        'tracking_stage_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.original_stage_id',
        'tracking_project_id.task_ids.state',
        'tracking_project_id.task_ids.active',  # Include active field changes
    )
    def _compute_current_stage_task_ids(self):
        """Filter tasks by their ORIGINAL stage (not current stage_id).
        
        Odoo's project module may archive completed tasks or move them to a different stage.
        We use original_stage_id to maintain stable filtering and include archived tasks.
        """
        Task = self.env['project.task'].with_context(active_test=False)
        for po in self:
            if po.tracking_stage_id and po.tracking_project_id:
                # Search for tasks including archived ones
                all_tasks = Task.search([
                    ('project_id', '=', po.tracking_project_id.id),
                    ('original_stage_id', '=', po.tracking_stage_id.id),
                ])
                po.current_stage_task_ids = all_tasks
            else:
                po.current_stage_task_ids = Task

    def _inverse_current_stage_task_ids(self):
        """Allow writes to tasks through the computed field."""
        # The inverse is a no-op because edits are made directly on task records
        # This method exists to make the field writable
        pass

    @api.depends(
        'tracking_project_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.state'
    )
    def _compute_tracking_tasks_complete(self):
        """Check if all tasks are Done or Cancelled."""
        for po in self:
            if not po.tracking_project_id:
                po.all_tracking_tasks_complete = False
                continue

            tasks = po.tracking_project_id.task_ids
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

                # Set initial stage (now that stages are associated)
                if new_project.type_ids:
                    po.tracking_stage_id = new_project.type_ids.sorted('sequence')[0]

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
