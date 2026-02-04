from odoo.tests.common import TransactionCase


class TestArchivedProject(TransactionCase):
    """Tests for handling archived projects in purchase tracking."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']

        # Create basic data
        cls.partner = cls.Partner.create({'name': 'Axiv Partner'})
        cls.product = cls.Product.create({'name': 'Axiv Product', 'type': 'consu'})

        # Create template
        cls.template = cls.Project.create({
            'name': 'Archived Logic Template',
            'is_purchase_tracking_template': True,
        })
        cls.stage1 = cls.Stage.create({
            'name': 'Stage 1',
            'sequence': 10,
            'project_ids': [(4, cls.template.id)],
        })
        
        cls.Task.create({
            'name': 'Task 1',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })

    def _create_confirmed_po(self):
        po = self.PurchaseOrder.create({
            'partner_id': self.partner.id,
            'tracking_template_id': self.template.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 1,
                'price_unit': 100,
            })],
        })
        po.button_confirm()
        return po

    def test_archived_project_flag(self):
        """Test is_project_archived computes correctly."""
        po = self._create_confirmed_po()
        self.assertFalse(po.is_project_archived)
        
        # Archive the project
        po.tracking_project_id.active = False
        po.invalidate_recordset(['is_project_archived'])
        
        self.assertTrue(po.is_project_archived)

    def test_completion_logic_archived_project(self):
        """Test all_tracking_tasks_complete works with archived project."""
        po = self._create_confirmed_po()
        
        # Archive project
        po.tracking_project_id.active = False
        
        # Task is not done yet
        po.invalidate_recordset(['all_tracking_tasks_complete'])
        self.assertFalse(po.all_tracking_tasks_complete)
        
        # Complete task (need to find it blindly because strictly it's inactive)
        task = self.env['project.task'].with_context(active_test=False).search([
            ('project_id', '=', po.tracking_project_id.id)
        ])
        task.state = '1_done'
        
        # Check completion
        po.invalidate_recordset(['all_tracking_tasks_complete'])
        self.assertTrue(po.all_tracking_tasks_complete)

