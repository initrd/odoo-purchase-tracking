from odoo.tests.common import TransactionCase
from odoo.exceptions import UserError


class TestPOIntegration(TransactionCase):
    """Tests for Purchase Order and template integration (T-2.x)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']

        # Create test partner
        cls.partner = cls.Partner.create({
            'name': 'Test Vendor',
            'supplier_rank': 1,
        })

        # Create test product
        cls.product = cls.Product.create({
            'name': 'Test Product',
            'type': 'consu',
            'standard_price': 100.0,
        })

        # Create template project with stages and tasks
        cls.template = cls.Project.create({
            'name': 'Test Template',
            'is_purchase_tracking_template': True,
        })

        cls.stage1 = cls.Stage.create({
            'name': 'Stage 1 - PO Made',
            'sequence': 1,
            'project_ids': [(4, cls.template.id)],
        })
        cls.stage2 = cls.Stage.create({
            'name': 'Stage 2 - Order Processed',
            'sequence': 2,
            'project_ids': [(4, cls.template.id)],
        })

        cls.task1 = cls.Task.create({
            'name': 'Task 1 - Advance',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.task2 = cls.Task.create({
            'name': 'Task 2 - Artwork',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.task3 = cls.Task.create({
            'name': 'Task 3 - Quality Check',
            'project_id': cls.template.id,
            'stage_id': cls.stage2.id,
        })

    def _create_po(self, template=None):
        """Helper to create a Purchase Order."""
        vals = {
            'partner_id': self.partner.id,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 10,
                'price_unit': 100.0,
            })],
        }
        if template:
            vals['tracking_template_id'] = template.id
        return self.PurchaseOrder.create(vals)

    def test_01_confirm_po_creates_project(self):
        """T-2.2: Confirm PO with template creates tracking project."""
        po = self._create_po(self.template)
        self.assertFalse(po.tracking_project_id)

        po.button_confirm()

        self.assertTrue(po.tracking_project_id)
        self.assertNotEqual(po.tracking_project_id, self.template)

    def test_02_project_name_matches_po(self):
        """T-2.3: Created project name = PO number."""
        po = self._create_po(self.template)
        po.button_confirm()

        self.assertEqual(po.tracking_project_id.name, po.name)

    def test_03_project_po_linkage(self):
        """T-2.4: Project links back to PO."""
        po = self._create_po(self.template)
        po.button_confirm()

        self.assertEqual(po.tracking_project_id.purchase_order_id, po)

    def test_04_initial_stage_set_on_confirm(self):
        """Initial tracking_stage_id is set to first stage on confirmation."""
        po = self._create_po(self.template)
        po.button_confirm()

        # tracking_stage_id should be set to first stage (by sequence)
        self.assertTrue(po.tracking_stage_id)
        # First stage in our template is Stage 1 - PO Made (sequence=1)
        self.assertEqual(po.tracking_stage_id.sequence, 1)

    def test_05_tasks_duplicated(self):
        """T-2.5: All template tasks are duplicated."""
        po = self._create_po(self.template)
        po.button_confirm()

        # Template has 3 tasks
        self.assertEqual(len(po.tracking_project_id.task_ids), 3)

    def test_06_stages_duplicated(self):
        """T-2.6: Template stages are associated with new project."""
        po = self._create_po(self.template)
        po.button_confirm()

        # Check project has stages
        self.assertTrue(po.tracking_project_id.type_ids)

    def test_07_tasks_assigned_to_requester(self):
        """T-2.7: Tasks are assigned to PO requester."""
        po = self._create_po(self.template)
        po.button_confirm()

        requester = po.user_id or self.env.user
        for task in po.tracking_project_id.task_ids:
            self.assertIn(requester, task.user_ids)

    def test_08_template_not_modified(self):
        """Template should not be modified when PO is confirmed."""
        original_task_count = len(self.template.task_ids)
        
        po = self._create_po(self.template)
        po.button_confirm()

        # Template still has original tasks
        self.assertEqual(len(self.template.task_ids), original_task_count)
        # Template flag still set
        self.assertTrue(self.template.is_purchase_tracking_template)

    def test_09_cancel_po_archives_project(self):
        """T-6.1: Cancel PO archives the tracking project."""
        po = self._create_po(self.template)
        po.button_confirm()
        project = po.tracking_project_id

        self.assertTrue(project.active)

        po.button_cancel()

        self.assertFalse(project.active)
