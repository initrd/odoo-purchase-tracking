from odoo import api, fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    # Template flag - allows any project to be used as a purchase tracking template
    is_purchase_tracking_template = fields.Boolean(
        string='Use for Purchase Tracking',
        default=False,
        help='If checked, this project can be used as a template for purchase order tracking.',
    )

    # Link to purchase order (for duplicated projects, not templates)
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Purchase Order',
        readonly=True,
        ondelete='set null',
        index=True,
    )

    # Computed: Is this a tracking project instance (not template)?
    is_purchase_tracking = fields.Boolean(
        string='Is Purchase Tracking Project',
        compute='_compute_is_purchase_tracking',
        store=True,
    )

    @api.depends('purchase_order_id')
    def _compute_is_purchase_tracking(self):
        for project in self:
            project.is_purchase_tracking = bool(project.purchase_order_id)

    def copy(self, default=None):
        """Override copy to reset purchase tracking fields."""
        default = dict(default or {})
        if self.is_purchase_tracking_template:
            # When duplicating a template, don't keep the template flag
            default.setdefault('is_purchase_tracking_template', False)
        return super().copy(default)
