from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError

class TestTaskModification(TransactionCase):
    """Tests for task modification restrictions based on tracking stage."""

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

        # Create basic data
        cls.partner = cls.Partner.create({'name': 'Test Vendor'})
        cls.product = cls.Product.create({'name': 'Test Product', 'type': 'consu'})

        # Create template with 2 stages
        cls.template = cls.Project.create({
            'name': 'Modification Test Template',
            'is_purchase_tracking_template': True,
        })
        cls.stage1 = cls.Stage.create({
            'name': 'Stage 1',
            'sequence': 10,
            'project_ids': [(4, cls.template.id)],
        })
        cls.stage2 = cls.Stage.create({
            'name': 'Stage 2',
            'sequence': 20,
            'project_ids': [(4, cls.template.id)],
        })
        
        # Create tasks in template
        cls.task1_tmpl = cls.Task.create({
            'name': 'Task 1 Template',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.task2_tmpl = cls.Task.create({
            'name': 'Task 2 Template',
            'project_id': cls.template.id,
            'stage_id': cls.stage2.id,
        })

        # Create Users
        cls.regular_user = cls.Users.create({
            'name': 'Regular User',
            'login': 'reg_user_mod_test',
            'email': 'reg_mod@test.com',
            'groups_id': [(6, 0, [cls.env.ref('purchase.group_purchase_user').id])],
        })
        cls.manager_user = cls.Users.create({
            'name': 'Manager User',
            'login': 'mgr_user_mod_test',
            'email': 'mgr_mod@test.com',
            'groups_id': [(6, 0, [cls.env.ref('purchase.group_purchase_manager').id])],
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

    def test_regular_user_cannot_edit_future_tasks(self):
        """Regular user cannot edit tasks belonging to future stages."""
        po = self._create_confirmed_po()
        
        # Current stage is Stage 1
        self.assertEqual(po.tracking_stage_id.name, 'Stage 1')
        
        # Find actual tasks
        task1 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 1')
        task2 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 2')
        
        # Ensure tasks exist
        self.assertTrue(task1)
        self.assertTrue(task2)
        
        # Regular user CAN edit Stage 1 task (Current)
        task1.with_user(self.regular_user).write({'description': 'Updated Description'})
        self.assertEqual(task1.description, '<p>Updated Description</p>')
        
        # Regular user CANNOT edit Stage 2 task (Future)
        with self.assertRaises(AccessError):
            task2.with_user(self.regular_user).write({'description': 'Illegal Update'})
            
    def test_regular_user_cannot_edit_past_tasks(self):
        """Regular user cannot edit tasks belonging to past stages."""
        po = self._create_confirmed_po()
        
        # Advance to Stage 2 (Simulate logic: complete tasks + approve)
        # 1. Complete Stage 1 tasks
        task1 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 1')
        task1.state = '1_done'
        
        # 2. Request and Approve
        po.action_request_approval()
        po.pending_approval_id.with_user(self.manager_user).action_approve()
        
        # Check we are in Stage 2
        po.invalidate_recordset(['tracking_stage_id'])
        self.assertEqual(po.tracking_stage_id.name, 'Stage 2')
        
        # Attempt to edit Stage 1 task (Past)
        with self.assertRaises(AccessError):
            task1.with_user(self.regular_user).write({'name': 'New History Rewrite'})
            
    def test_manager_can_edit_any_task(self):
        """Managers can edit tasks in any stage (past, present, or future)."""
        po = self._create_confirmed_po()
        
        # Current Stage 1
        task1 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 1')
        task2 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 2')
        
        # Manager edits Future task
        task2.with_user(self.manager_user).write({'description': 'Manager Future Edit'})
        self.assertEqual(task2.description, '<p>Manager Future Edit</p>')
        
        # Advance to Stage 2
        task1.state = '1_done'
        po.action_request_approval()
        po.pending_approval_id.with_user(self.manager_user).action_approve()
        
        # Manager edits Past task
        task1.with_user(self.manager_user).write({'name': 'Manager Past Edit'})
        self.assertEqual(task1.name, 'Manager Past Edit')

    def test_technical_fields_ignored_by_restriction(self):
        """Technical fields like active or messages do not trigger the restriction."""
        # Note: 'active' logic depends on Odoo core, but we didn't include it in restricted_fields.
        # Let's test a non-restricted field if any relevant one involves write.
        # But our restricted set is broad: {'state', 'name', 'description', 'user_ids', 'date_deadline', 'tag_ids', 'priority'}
        # 'sequence' is not restricted.
        
        po = self._create_confirmed_po()
        task2 = po.tracking_project_id.task_ids.filtered(lambda t: t.original_stage_id.name == 'Stage 2')
        
        # Regular user writes to 'sequence' on future task -> Should Succeed
        # Assuming they have basic write access to the task model (which Purchase User does on Project Tasks linked to PO usually)
        # If they don't have basic ACL, this test fails for other reasons.
        # Purchase Users usually can read/write tasks in their projects.
        
        try:
            task2.with_user(self.regular_user).write({'sequence': 99})
        except AccessError:
            self.fail("Writing to non-restricted field 'sequence' should not raise AccessError")
            
        self.assertEqual(task2.sequence, 99)
