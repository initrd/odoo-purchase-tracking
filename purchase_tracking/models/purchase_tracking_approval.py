from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class PurchaseTrackingApproval(models.Model):
    """Model to track stage approval requests for purchase order tracking."""
    
    _name = 'purchase.tracking.approval'
    _description = 'Purchase Tracking Stage Approval'
    _order = 'create_date desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Purchase Order',
        required=True,
        ondelete='cascade',
        index=True,
    )
    
    from_stage_id = fields.Many2one(
        'project.task.type',
        string='From Stage',
        required=True,
        ondelete='restrict',
    )
    
    to_stage_id = fields.Many2one(
        'project.task.type',
        string='To Stage',
        ondelete='restrict',
        help='Next stage if approved. Empty for final stage approval.',
    )
    
    state = fields.Selection([
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ], string='Status', default='pending', required=True, tracking=True)
    
    requested_by = fields.Many2one(
        'res.users',
        string='Requested By',
        default=lambda self: self.env.user,
        required=True,
        readonly=True,
    )
    
    request_date = fields.Datetime(
        string='Request Date',
        default=fields.Datetime.now,
        readonly=True,
    )
    
    decision_by = fields.Many2one(
        'res.users',
        string='Decision By',
        readonly=True,
    )
    
    decision_date = fields.Datetime(
        string='Decision Date',
        readonly=True,
    )
    
    rejection_reason = fields.Text(
        string='Rejection Reason',
    )
    
    notes = fields.Text(
        string='Notes',
        help='Additional notes or comments for this approval request.',
    )
    
    # Computed field for display name
    display_name = fields.Char(compute='_compute_display_name')
    
    @api.depends('purchase_order_id', 'from_stage_id', 'state')
    def _compute_display_name(self):
        for approval in self:
            po_name = approval.purchase_order_id.name or ''
            stage_name = approval.from_stage_id.name or ''
            approval.display_name = f"{po_name} - {stage_name} ({approval.state})"

    def action_approve(self):
        """Approve the stage transition. Only managers can approve."""
        self.ensure_one()
        
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise AccessError("Only Purchase Managers can approve stage transitions.")
        
        if self.state != 'pending':
            raise UserError("This approval request has already been processed.")
        
        self.write({
            'state': 'approved',
            'decision_by': self.env.user.id,
            'decision_date': fields.Datetime.now(),
        })
        
        # Advance to next stage on the purchase order
        self.purchase_order_id._advance_tracking_stage()
        
        # Notify the requester
        self._notify_requester_approved()
        
        # Reload the view to reflect stage changes immediately
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

    def action_reject(self):
        """Reject the stage transition. Opens wizard for rejection reason."""
        self.ensure_one()
        
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise AccessError("Only Purchase Managers can reject stage transitions.")
        
        if self.state != 'pending':
            raise UserError("This approval request has already been processed.")
        
        # Open rejection wizard
        return {
            'type': 'ir.actions.act_window',
            'name': 'Reject Approval',
            'res_model': 'purchase.tracking.approval.reject.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_approval_id': self.id,
            },
        }

    def action_reject_with_reason(self, reason):
        """Called by the rejection wizard to complete rejection."""
        self.ensure_one()
        
        if not self.env.user.has_group('purchase.group_purchase_manager'):
            raise AccessError("Only Purchase Managers can reject stage transitions.")
        
        self.write({
            'state': 'rejected',
            'decision_by': self.env.user.id,
            'decision_date': fields.Datetime.now(),
            'rejection_reason': reason,
        })
        
        # Notify the requester about rejection
        self._notify_requester_rejected()
        
        return True

    def _notify_requester_approved(self):
        """Send notification to the requester about approval."""
        self.ensure_one()
        self.message_post(
            body=f"Stage transition approved by {self.decision_by.name}.",
            message_type='notification',
            subtype_xmlid='mail.mt_comment',
            partner_ids=self.requested_by.partner_id.ids,
        )

    def _notify_requester_rejected(self):
        """Send notification to the requester about rejection."""
        self.ensure_one()
        body = f"Stage transition rejected by {self.decision_by.name}."
        if self.rejection_reason:
            body += f"\n\nReason: {self.rejection_reason}"
        self.message_post(
            body=body,
            message_type='notification',
            subtype_xmlid='mail.mt_comment',
            partner_ids=self.requested_by.partner_id.ids,
        )

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to notify managers about new approval requests."""
        approvals = super().create(vals_list)
        for approval in approvals:
            approval._notify_managers()
        return approvals

    def _notify_managers(self):
        """Notify all purchase managers about this approval request."""
        self.ensure_one()
        
        # Get all purchase managers
        manager_group = self.env.ref('purchase.group_purchase_manager')
        managers = self.env['res.users'].search([
            ('groups_id', 'in', manager_group.id),
            ('id', '!=', self.requested_by.id),  # Don't notify the requester
        ])
        
        if managers:
            # Create activity for first manager (can be picked up by any)
            # Use sudo() to ensure the activity can be created by any user (e.g. regular purchase user)
            self.sudo().activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=managers[0].id,
                summary=f"Approve stage transition: {self.purchase_order_id.name}",
                note=f"Stage '{self.from_stage_id.name}' tasks are complete. Approval required to proceed.",
            )
            
            # Post notification
            partner_ids = managers.mapped('partner_id').ids
            self.message_post(
                body=f"Stage transition approval requested by {self.requested_by.name} for {self.purchase_order_id.name}.",
                message_type='notification',
                subtype_xmlid='mail.mt_comment',
                partner_ids=partner_ids,
            )
