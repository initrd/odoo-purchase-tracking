from odoo.tests.common import TransactionCase


class TestReceiveProducts(TransactionCase):
    """Tests for Receive Products blocking (T-4.x)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']

        # Create test data
        cls.partner = cls.Partner.create({
            'name': 'Test Vendor',
            'supplier_rank': 1,
        })
        cls.product = cls.Product.create({
            'name': 'Test Product',
            'type': 'consu',
        })

        # Create template with tasks
        cls.template = cls.Project.create({
            'name': 'Receive Test Template',
            'is_purchase_tracking_template': True,
        })
        cls.stage = cls.Stage.create({
            'name': 'Stage 1',
            'sequence': 1,
            'project_ids': [(4, cls.template.id)],
        })
        cls.Task.create({
            'name': 'Task 1',
            'project_id': cls.template.id,
            'stage_id': cls.stage.id,
        })
        cls.Task.create({
            'name': 'Task 2',
            'project_id': cls.template.id,
            'stage_id': cls.stage.id,
        })

    def _create_and_confirm_po(self):
        """Helper to create and confirm a PO."""
        po = self.PurchaseOrder.create({
            'partner_id': self.partner.id,
            'tracking_template_id': self.template.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 1,
                'price_unit': 100.0,
            })],
        })
        po.button_confirm()
        return po

    def test_01_cannot_receive_with_pending_tasks(self):
        """T-4.1: can_receive_products = False with pending tasks."""
        po = self._create_and_confirm_po()

        # No tasks completed
        self.assertFalse(po.can_receive_products)
        self.assertFalse(po.all_tracking_tasks_complete)

    def test_02_can_receive_when_all_done(self):
        """T-4.2: can_receive_products = True when all tasks done."""
        po = self._create_and_confirm_po()

        # Complete all tasks
        for task in po.tracking_project_id.task_ids:
            task.state = '1_done'

        po.invalidate_recordset(['all_tracking_tasks_complete', 'can_receive_products'])

        self.assertTrue(po.all_tracking_tasks_complete)
        self.assertTrue(po.can_receive_products)

    def test_03_can_receive_with_cancelled_tasks(self):
        """T-4.3: Cancelled tasks don't block receive."""
        po = self._create_and_confirm_po()

        tasks = po.tracking_project_id.task_ids
        # One done, one cancelled
        tasks[0].state = '1_done'
        tasks[1].state = '1_canceled'

        po.invalidate_recordset(['all_tracking_tasks_complete', 'can_receive_products'])

        self.assertTrue(po.all_tracking_tasks_complete)
        self.assertTrue(po.can_receive_products)

    def test_04_partial_completion_blocks_receive(self):
        """Partial completion still blocks receive."""
        po = self._create_and_confirm_po()

        tasks = po.tracking_project_id.task_ids
        # Only complete one task
        tasks[0].state = '1_done'

        po.invalidate_recordset(['all_tracking_tasks_complete', 'can_receive_products'])

        self.assertFalse(po.all_tracking_tasks_complete)
        self.assertFalse(po.can_receive_products)

    def test_05_progress_calculation(self):
        """Test tracking progress calculation."""
        po = self._create_and_confirm_po()

        # 0% initially
        self.assertEqual(po.tracking_progress, 0.0)

        # Complete one of two tasks = 50%
        tasks = po.tracking_project_id.task_ids
        tasks[0].state = '1_done'
        po.invalidate_recordset(['tracking_progress'])
        self.assertEqual(po.tracking_progress, 50.0)

        # Complete both = 100%
        tasks[1].state = '1_done'
        po.invalidate_recordset(['tracking_progress'])
        self.assertEqual(po.tracking_progress, 100.0)
