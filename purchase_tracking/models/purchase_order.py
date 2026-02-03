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

    # Computed: Current tracking stage
    tracking_stage_id = fields.Many2one(
        'project.task.type',
        string='Current Stage',
        compute='_compute_tracking_stage',
        store=True,
    )

    # Computed: All tasks complete?
    all_tracking_tasks_complete = fields.Boolean(
        string='All Tasks Complete',
        compute='_compute_tracking_tasks_complete',
        store=True,
    )

    # Computed: Progress (for display)
    tracking_progress = fields.Float(
        string='Tracking Progress',
        compute='_compute_tracking_progress',
    )

    # Computed: Can receive products?
    can_receive_products = fields.Boolean(
        string='Can Receive Products',
        compute='_compute_can_receive_products',
    )

    # Related: Tracking tasks (for embedded view in Tracking tab)
    tracking_task_ids = fields.One2many(
        related='tracking_project_id.task_ids',
        string='Tracking Tasks',
        readonly=False,
    )

    # Related: Tracking stages (for status bar)
    tracking_stage_ids = fields.Many2many(
        related='tracking_project_id.type_ids',
        string='Tracking Stages',
    )

    @api.depends(
        'tracking_project_id',
        'tracking_project_id.task_ids',
        'tracking_project_id.task_ids.stage_id',
        'tracking_project_id.task_ids.state'
    )
    def _compute_tracking_stage(self):
        """Current stage = first stage (by sequence) with any incomplete task."""
        for po in self:
            if not po.tracking_project_id:
                po.tracking_stage_id = False
                continue

            # Get all stages ordered by sequence
            stages = po.tracking_project_id.type_ids.sorted('sequence')
            if not stages:
                po.tracking_stage_id = False
                continue

            current_stage = False
            for stage in stages:
                tasks_in_stage = po.tracking_project_id.task_ids.filtered(
                    lambda t, s=stage: t.stage_id == s
                )
                # Check if any task is not Done and not Cancelled
                incomplete = tasks_in_stage.filtered(
                    lambda t: t.state not in ('1_done', '1_canceled')
                )
                if incomplete:
                    current_stage = stage
                    break

            # If all stages complete, show last stage
            if not current_stage and stages:
                current_stage = stages[-1]

            po.tracking_stage_id = current_stage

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

    @api.depends('tracking_project_id', 'tracking_project_id.task_ids', 'tracking_project_id.task_ids.state')
    def _compute_tracking_progress(self):
        """Calculate progress percentage."""
        for po in self:
            if not po.tracking_project_id or not po.tracking_project_id.task_ids:
                po.tracking_progress = 0.0
                continue

            tasks = po.tracking_project_id.task_ids
            completed = tasks.filtered(lambda t: t.state in ('1_done', '1_canceled'))
            po.tracking_progress = (len(completed) / len(tasks)) * 100 if tasks else 0.0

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
                # Duplicate the template project
                new_project = po.tracking_template_id.copy({
                    'name': po.name,
                    'is_purchase_tracking_template': False,
                    'purchase_order_id': po.id,
                })
                po.tracking_project_id = new_project

                # Assign all tasks to the PO requester (user_id)
                requester = po.user_id or self.env.user
                for task in new_project.task_ids:
                    task.user_ids = [(6, 0, [requester.id])]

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
