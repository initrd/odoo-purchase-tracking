from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError


class TestAccessControl(TransactionCase):
    """Tests for access control (T-8.x)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']
        cls.Users = cls.env['res.users']

        # Create test users
        cls.user_regular = cls.Users.create({
            'name': 'Regular User',
            'login': 'regular_user',
            'email': 'regular@test.com',
            'groups_id': [(6, 0, [
                cls.env.ref('purchase.group_purchase_user').id,
            ])],
        })
        
        cls.user_manager = cls.Users.create({
            'name': 'Purchase Manager',
            'login': 'purchase_manager',
            'email': 'manager@test.com',
            'groups_id': [(6, 0, [
                cls.env.ref('purchase.group_purchase_manager').id,
            ])],
        })

        # Create test data
        cls.partner = cls.Partner.create({
            'name': 'Test Vendor',
            'supplier_rank': 1,
        })
        cls.product = cls.Product.create({
            'name': 'Test Product',
            'type': 'consu',
        })

        # Create template
        cls.template = cls.Project.create({
            'name': 'Access Test Template',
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

    def _create_and_confirm_po(self, user=None):
        """Helper to create and confirm a PO."""
        env = self.env
        if user:
            env = self.env(user=user)
        
        po = env['purchase.order'].create({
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

    def test_01_assigned_user_can_complete_task(self):
        """T-8.1: Assigned user can complete their own task."""
        po = self._create_and_confirm_po()
        task = po.tracking_project_id.task_ids[0]
        
        # Assign to regular user
        task.user_ids = [(6, 0, [self.user_regular.id])]
        
        # Regular user should be able to complete
        task_as_user = task.with_user(self.user_regular)
        task_as_user.state = '1_done'
        
        self.assertEqual(task.state, '1_done')

    def test_02_non_assigned_user_cannot_complete_task(self):
        """T-8.2: Non-assigned user cannot complete task."""
        po = self._create_and_confirm_po()
        task = po.tracking_project_id.task_ids[0]
        
        # Assign to manager
        task.user_ids = [(6, 0, [self.user_manager.id])]
        
        # Regular user (not assigned) should NOT be able to complete
        task_as_user = task.with_user(self.user_regular)
        
        with self.assertRaises(AccessError):
            task_as_user.state = '1_done'

    def test_03_manager_can_complete_any_task(self):
        """T-8.3: Purchase Manager can complete any task."""
        po = self._create_and_confirm_po()
        task = po.tracking_project_id.task_ids[0]
        
        # Assign to regular user
        task.user_ids = [(6, 0, [self.user_regular.id])]
        
        # Manager should still be able to complete
        task_as_manager = task.with_user(self.user_manager)
        task_as_manager.state = '1_done'
        
        self.assertEqual(task.state, '1_done')

    def test_04_non_tracking_tasks_unrestricted(self):
        """Regular project tasks (not purchase tracking) have no restriction."""
        # Create a regular project (not for purchase tracking)
        regular_project = self.Project.create({
            'name': 'Regular Project',
            'is_purchase_tracking_template': False,
        })
        stage = self.Stage.create({
            'name': 'Regular Stage',
            'project_ids': [(4, regular_project.id)],
        })
        task = self.Task.create({
            'name': 'Regular Task',
            'project_id': regular_project.id,
            'stage_id': stage.id,
            'user_ids': [(6, 0, [self.user_manager.id])],  # Assigned to manager
        })
        
        # Regular user (not assigned) should be able to modify
        # because it's not a purchase tracking task
        task_as_user = task.with_user(self.user_regular)
        # This should not raise AccessError
        task_as_user.state = '1_done'
        
        self.assertEqual(task.state, '1_done')
