from odoo import api, fields, models
from odoo.exceptions import UserError


class ApprovalRejectWizard(models.TransientModel):
    """Wizard for rejecting an approval with a reason."""
    
    _name = 'purchase.tracking.approval.reject.wizard'
    _description = 'Rejection Reason Wizard'

    approval_id = fields.Many2one(
        'purchase.tracking.approval',
        string='Approval Request',
        required=True,
        ondelete='cascade',
    )
    
    rejection_reason = fields.Text(
        string='Rejection Reason',
        required=True,
        help='Please provide a reason for rejecting this stage transition.',
    )

    def action_confirm_reject(self):
        """Confirm the rejection with the provided reason."""
        self.ensure_one()
        
        if not self.rejection_reason:
            raise UserError("Please provide a rejection reason.")
        
        self.approval_id.action_reject_with_reason(self.rejection_reason)
        
        return {'type': 'ir.actions.act_window_close'}
