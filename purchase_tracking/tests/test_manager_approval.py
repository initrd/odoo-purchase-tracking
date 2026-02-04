from odoo.tests.common import TransactionCase
from odoo.exceptions import AccessError, UserError


class TestManagerApproval(TransactionCase):
    """Tests for Part 2: Manager Approval Workflow (T-5.x test cases)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Approval = cls.env['purchase.tracking.approval']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']
        cls.Users = cls.env['res.users']

        # Create partner and product
        cls.partner = cls.Partner.create({'name': 'Test Vendor'})
        cls.product = cls.Product.create({
            'name': 'Test Product',
            'type': 'consu',
        })

        # Create template with two stages
        cls.template = cls.Project.create({
            'name': 'Test Template',
            'is_purchase_tracking_template': True,
        })
        cls.stage1 = cls.Stage.create({
            'name': 'Stage 1',
            'sequence': 1,
            'project_ids': [(4, cls.template.id)],
        })
        cls.stage2 = cls.Stage.create({
            'name': 'Stage 2',
            'sequence': 2,
            'project_ids': [(4, cls.template.id)],
        })
        cls.task1 = cls.Task.create({
            'name': 'Task 1',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.task2 = cls.Task.create({
            'name': 'Task 2',
            'project_id': cls.template.id,
            'stage_id': cls.stage2.id,
        })

        # Create a regular user (non-manager)
        cls.regular_user = cls.Users.create({
            'name': 'Regular User',
            'login': 'regular_user_test',
            'email': 'regular@test.com',
            'groups_id': [(6, 0, [
                cls.env.ref('purchase.group_purchase_user').id,
            ])],
        })

        # Create a manager user
        cls.manager_user = cls.Users.create({
            'name': 'Manager User',
            'login': 'manager_user_test',
            'email': 'manager@test.com',
            'groups_id': [(6, 0, [
                cls.env.ref('purchase.group_purchase_manager').id,
            ])],
        })

    def _create_confirmed_po(self):
        """Helper to create and confirm a PO with tracking."""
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

    def _complete_current_stage_tasks(self, po):
        """Helper to complete all tasks in the current tracking stage."""
        Task = self.env['project.task'].with_context(active_test=False)
        current_stage = po.tracking_stage_id
        stage_tasks = Task.search([
            ('project_id', '=', po.tracking_project_id.id),
            ('original_stage_id', '=', current_stage.id),
        ])
        for task in stage_tasks:
            task.state = '1_done'

    def test_request_approval_incomplete_tasks_fails(self):
        """T-5.1: Request approval with incomplete tasks raises error."""
        po = self._create_confirmed_po()
        
        # Tasks are not complete, should raise error
        with self.assertRaises(UserError):
            po.action_request_approval()

    def test_request_approval_creates_request(self):
        """T-5.2: Request approval with all tasks complete creates approval request."""
        po = self._create_confirmed_po()
        
        # Complete current stage tasks
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        
        # Verify can_request_approval is True
        self.assertTrue(po.current_stage_tasks_complete)
        self.assertTrue(po.can_request_approval)
        
        # Request approval
        po.action_request_approval()
        
        # Verify approval was created
        self.assertEqual(len(po.approval_ids), 1)
        self.assertEqual(po.approval_ids[0].state, 'pending')
        self.assertEqual(po.approval_ids[0].from_stage_id, po.tracking_stage_id)

    def test_manager_approves_stage_transition(self):
        """T-5.3: Manager approves stage transition - stage advances."""
        po = self._create_confirmed_po()
        
        # Complete stage 1 tasks and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        self.assertTrue(approval)
        
        # Approve as manager
        approval_sudo = approval.with_user(self.manager_user)
        approval_sudo.action_approve()
        
        # Verify approval was approved
        self.assertEqual(approval.state, 'approved')
        self.assertEqual(approval.decision_by, self.manager_user)

    def test_manager_rejects_stage_transition(self):
        """T-5.4: Manager rejects stage transition - stage remains, users notified."""
        po = self._create_confirmed_po()
        
        # Complete stage 1 tasks and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        
        # Reject as manager with reason
        approval_manager = approval.with_user(self.manager_user)
        approval_manager.action_reject_with_reason("Quality check not documented")
        
        # Verify rejection
        self.assertEqual(approval.state, 'rejected')
        self.assertEqual(approval.rejection_reason, "Quality check not documented")
        self.assertEqual(approval.decision_by, self.manager_user)

    def test_non_manager_cannot_approve(self):
        """T-5.5: Non-manager attempts approval - permission denied."""
        po = self._create_confirmed_po()
        
        # Complete stage and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        
        # Try to approve as regular user - should fail
        approval_regular = approval.with_user(self.regular_user)
        with self.assertRaises(AccessError):
            approval_regular.action_approve()

    def test_non_manager_cannot_reject(self):
        """T-5.5 (variant): Non-manager attempts rejection - permission denied."""
        po = self._create_confirmed_po()
        
        # Complete stage and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        
        # Try to reject as regular user - should fail
        approval_regular = approval.with_user(self.regular_user)
        with self.assertRaises(AccessError):
            approval_regular.action_reject_with_reason("Test reason")

    def test_approval_history_logged(self):
        """T-5.6: Approval history is logged with user and timestamp."""
        po = self._create_confirmed_po()
        
        # Complete stage and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        
        # Verify request details
        self.assertTrue(approval.request_date)
        self.assertEqual(approval.requested_by, self.env.user)
        
        # Approve as manager
        approval_manager = approval.with_user(self.manager_user)
        approval_manager.action_approve()
        
        # Verify decision details
        self.assertTrue(approval.decision_date)
        self.assertEqual(approval.decision_by, self.manager_user)

    def test_cannot_request_approval_twice(self):
        """Cannot request approval if one is already pending."""
        po = self._create_confirmed_po()
        
        # Complete stage and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        # Try to request again - should fail
        with self.assertRaises(UserError):
            po.action_request_approval()

    def test_can_request_approval_after_rejection(self):
        """Can request new approval after rejection."""
        po = self._create_confirmed_po()
        
        # Complete stage and request approval
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        po.action_request_approval()
        
        approval = po.pending_approval_id
        
        # Reject
        approval_manager = approval.with_user(self.manager_user)
        approval_manager.action_reject_with_reason("Need documentation")
        
        po.invalidate_recordset()
        
        # Should be able to request again
        self.assertTrue(po.can_request_approval)
        po.action_request_approval()
        
        # New approval should exist
        self.assertEqual(len(po.approval_ids), 2)
        new_approval = po.approval_ids.filtered(lambda a: a.state == 'pending')
        self.assertEqual(len(new_approval), 1)

    def test_no_approval_needed_when_all_tasks_complete(self):
        """No approval needed when all tasks across all stages are complete."""
        po = self._create_confirmed_po()
        Task = self.env['project.task'].with_context(active_test=False)
        
        # Complete ALL tasks
        all_tasks = Task.search([('project_id', '=', po.tracking_project_id.id)])
        for task in all_tasks:
            task.state = '1_done'
        
        po.invalidate_recordset()
        
        # Should not be able to request approval
        self.assertTrue(po.all_tracking_tasks_complete)
        self.assertFalse(po.can_request_approval)
        
        with self.assertRaises(UserError):
            po.action_request_approval()

    def test_stage_remains_until_approval(self):
        """Stage does NOT advance automatically when tasks complete (must wait for approval)."""
        po = self._create_confirmed_po()
        
        # Initial stage is Stage 1
        self.assertEqual(po.tracking_stage_id, self.stage1)
        
        # Complete stage 1 tasks
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset(['tracking_stage_id'])
        
        # Should STILL be at Stage 1 (waiting approval)
        self.assertEqual(po.tracking_stage_id, self.stage1)
        
        # Request approval
        po.action_request_approval()
        approval = po.pending_approval_id
        
        # Still Stage 1 while pending
        po.invalidate_recordset(['tracking_stage_id'])
        self.assertEqual(po.tracking_stage_id, self.stage1)
        
        # Approve
        approval.with_user(self.manager_user).action_approve()
        
        # NOW it should advance to Stage 2
        po.invalidate_recordset(['tracking_stage_id'])
        self.assertEqual(po.tracking_stage_id, self.stage2)

    def test_regular_user_can_request_approval(self):
        """Part 2 T-5.2 (variant): Regular user can request approval (sudo check)."""
        po = self._create_confirmed_po()
        
        # Complete stage 1 tasks
        self._complete_current_stage_tasks(po)
        po.invalidate_recordset()
        
        # Request approval as REGULAR USER
        # This triggers _notify_managers which creates an activity.
        # Before the fix, this raised AccessError due to activity creation.
        po.with_user(self.regular_user).action_request_approval()
        
        # Verify approval was created
        approval = po.approval_ids.filtered(lambda a: a.state == 'pending')
        self.assertTrue(approval)
        self.assertEqual(approval.requested_by, self.regular_user)


