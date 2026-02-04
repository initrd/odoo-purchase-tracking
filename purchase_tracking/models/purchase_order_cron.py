from odoo import api, fields, models

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    @api.model
    def _cron_archive_completed_tracking_projects(self):
        """Archive tracking projects for POs received more than 15 days ago."""
        from datetime import timedelta
        cutoff_datetime = fields.Datetime.now() - timedelta(days=15)
        
        # Find candidate POs:
        # - Has a tracking project
        # - Goods received (effective_date set)
        # - Receipt was more than 15 days ago
        pos = self.search([
            ('tracking_project_id', '!=', False),
            ('effective_date', '!=', False),
            ('effective_date', '<=', cutoff_datetime),
            ('state', 'in', ['purchase', 'done']),
        ])
        
        for po in pos:
            # Check if project is currently active
            project = po.with_context(active_test=True).tracking_project_id
            if not project:
                continue
                
            # Ensure no pending pickings (incomplete delivery)
            ongoing_pickings = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
            if ongoing_pickings:
                continue
                
            # Archive the project
            project.write({'active': False})
            po.message_post(body="Tracking project archived automatically (15 days after receipt).")
