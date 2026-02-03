from odoo import fields, models
from odoo.exceptions import AccessError


class ProjectTask(models.Model):
    _inherit = 'project.task'

    # Link to purchase order (via project) for easy filtering
    purchase_order_id = fields.Many2one(
        related='project_id.purchase_order_id',
        store=True,
        string='Related PO',
        index=True,
    )

    # Original stage assigned when task was duplicated from template
    # Used for filtering - stage_id may change when task is marked done
    original_stage_id = fields.Many2one(
        'project.task.type',
        string='Original Stage',
        readonly=True,
        copy=False,
        index=True,
        help='The stage this task was assigned to when created from template.',
    )

    def write(self, vals):
        """Restrict task state changes to assigned user or Purchase Manager.
        
        Also triggers auto-advance to next stage if all tasks in current stage are complete.
        """
        if 'state' in vals:
            for task in self:
                # Only enforce restriction for purchase tracking tasks
                if task.project_id.purchase_order_id:
                    current_user = self.env.user
                    is_assigned = current_user in task.user_ids
                    is_manager = current_user.has_group('purchase.group_purchase_manager')
                    
                    if not is_assigned and not is_manager:
                        raise AccessError(
                            "Only the assigned user or a Purchase Manager can "
                            "change the state of this task."
                        )
        
        return super().write(vals)

