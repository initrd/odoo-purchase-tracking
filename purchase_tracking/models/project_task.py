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
        """Restrict task changes based on stage and user permissions.
        
        Rules:
        1. Only tasks in the current stage can be modified
        2. Only assigned user or Purchase Manager can change state
        """
        # Restriction applies if modifying core task fields
        # (excludes technical fields like messages, followers, etc.)
        restricted_fields = {'state', 'name', 'description', 'user_ids', 'date_deadline', 'tag_ids', 'priority'}
        
        if any(f in vals for f in restricted_fields):
            for task in self:
                po = task.project_id.purchase_order_id
                # Only enforce restrictions for purchase tracking tasks
                if not po:
                    continue
                
                # Check 1: Task must be in the current stage
                if task.original_stage_id and po.tracking_stage_id:
                    if task.original_stage_id != po.tracking_stage_id:
                        current_user = self.env.user
                        is_manager = current_user.has_group('purchase.group_purchase_manager')
                        if not is_manager:
                            raise AccessError(
                                f"You can only modify tasks in the current stage "
                                f"({po.tracking_stage_id.name}). This task belongs to "
                                f"'{task.original_stage_id.name}'."
                            )
                
                # Check 2: Only assigned user or manager can change state
                if 'state' in vals:
                    current_user = self.env.user
                    is_assigned = current_user in task.user_ids
                    is_manager = current_user.has_group('purchase.group_purchase_manager')
                    
                    if not is_assigned and not is_manager:
                        raise AccessError(
                            "Only the assigned user or a Purchase Manager can "
                            "change the state of this task."
                        )
        
        return super().write(vals)
