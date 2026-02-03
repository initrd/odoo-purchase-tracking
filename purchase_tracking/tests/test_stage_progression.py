from odoo.tests.common import TransactionCase


class TestStageProgression(TransactionCase):
    """Tests for stage progression logic (T-3.x).
    
    Note: tracking_stage_id is now a manual field that can be set by the user.
    It is initialized to the first stage on PO confirmation.
    current_stage_task_ids filters tasks based on the selected stage.
    """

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

        # Create template with 3 stages
        cls.template = cls.Project.create({
            'name': 'Stage Test Template',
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
        cls.stage3 = cls.Stage.create({
            'name': 'Stage 3',
            'sequence': 30,
            'project_ids': [(4, cls.template.id)],
        })

        # Create tasks in each stage
        cls.Task.create({
            'name': 'Task 1A',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.Task.create({
            'name': 'Task 1B',
            'project_id': cls.template.id,
            'stage_id': cls.stage1.id,
        })
        cls.Task.create({
            'name': 'Task 2A',
            'project_id': cls.template.id,
            'stage_id': cls.stage2.id,
        })
        cls.Task.create({
            'name': 'Task 3A',
            'project_id': cls.template.id,
            'stage_id': cls.stage3.id,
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

    def test_01_initial_stage_is_first(self):
        """T-3.1: Initial stage = first stage (by sequence) on PO confirmation."""
        po = self._create_and_confirm_po()

        # Current stage should be Stage 1 (first by sequence)
        self.assertEqual(po.tracking_stage_id.name, 'Stage 1')

    def test_02_current_stage_task_ids_filters_by_original_stage(self):
        """current_stage_task_ids filters by original_stage_id."""
        po = self._create_and_confirm_po()

        # Initial stage is Stage 1
        self.assertEqual(po.tracking_stage_id.name, 'Stage 1')

        # current_stage_task_ids should show only tasks with original_stage_id = Stage 1
        self.assertEqual(len(po.current_stage_task_ids), 2)
        for task in po.current_stage_task_ids:
            self.assertEqual(task.original_stage_id.name, 'Stage 1')

    def test_03_change_stage_updates_current_stage_task_ids(self):
        """Changing tracking_stage_id updates current_stage_task_ids."""
        po = self._create_and_confirm_po()

        # Get the duplicated Stage 2 from the tracking project
        stage2_in_project = po.tracking_project_id.type_ids.filtered(
            lambda s: s.name == 'Stage 2'
        )

        # Change to Stage 2
        po.tracking_stage_id = stage2_in_project

        # current_stage_task_ids should now show tasks with original_stage_id = Stage 2
        po.invalidate_recordset(['current_stage_task_ids'])
        self.assertEqual(len(po.current_stage_task_ids), 1)
        self.assertEqual(po.current_stage_task_ids[0].original_stage_id.name, 'Stage 2')

    def test_04_all_tasks_complete_calculation(self):
        """all_tracking_tasks_complete checks ALL tasks, not just current stage."""
        po = self._create_and_confirm_po()

        # Complete only Stage 1 tasks
        stage1_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 1'
        )
        for task in stage1_tasks:
            task.state = '1_done'

        po.invalidate_recordset(['all_tracking_tasks_complete'])

        # Should still be False because not all tasks are complete
        self.assertFalse(po.all_tracking_tasks_complete)

    def test_05_cancelled_task_counts_as_complete(self):
        """Cancelled tasks don't block all_tracking_tasks_complete."""
        po = self._create_and_confirm_po()

        # Complete all tasks (mix of done and cancelled)
        for i, task in enumerate(po.tracking_project_id.task_ids):
            if i % 2 == 0:
                task.state = '1_done'
            else:
                task.state = '1_canceled'

        po.invalidate_recordset(['all_tracking_tasks_complete'])

        self.assertTrue(po.all_tracking_tasks_complete)

    def test_06_manual_stage_change_persists(self):
        """tracking_stage_id can be manually changed and persists."""
        po = self._create_and_confirm_po()

        # Get Stage 3 from tracking project
        stage3_in_project = po.tracking_project_id.type_ids.filtered(
            lambda s: s.name == 'Stage 3'
        )

        # Manually set to Stage 3
        po.tracking_stage_id = stage3_in_project

        # Read back and verify
        po.invalidate_recordset(['tracking_stage_id'])
        self.assertEqual(po.tracking_stage_id.name, 'Stage 3')

    def test_07_tracking_task_ids_shows_all_tasks(self):
        """tracking_task_ids shows ALL tasks regardless of stage or state."""
        po = self._create_and_confirm_po()

        # Should have all 4 tasks from template
        self.assertEqual(len(po.tracking_task_ids), 4)

        # Complete some tasks
        po.tracking_task_ids[0].state = '1_done'
        po.tracking_task_ids[1].state = '1_canceled'

        # tracking_task_ids should still show all 4 tasks
        po.invalidate_recordset(['tracking_task_ids'])
        self.assertEqual(len(po.tracking_task_ids), 4)

    def test_08_completed_tasks_remain_in_current_stage_list(self):
        """Completed tasks stay visible in current_stage_task_ids.
        
        Odoo 18 archives tasks (active=False) when marked Done.
        We use with_context(active_test=False) to include archived tasks,
        and filter by original_stage_id so completed tasks remain visible.
        """
        po = self._create_and_confirm_po()

        # Get initial count of Stage 1 tasks
        initial_count = len(po.current_stage_task_ids)
        self.assertEqual(initial_count, 2)  # Stage 1 has 2 tasks

        # Complete one task
        task_to_complete = po.current_stage_task_ids[0]
        task_to_complete.state = '1_done'

        # Refresh and check - completed task should still be visible
        po.invalidate_recordset(['current_stage_task_ids'])
        self.assertEqual(len(po.current_stage_task_ids), 2)

        # The completed task should still be in the list (even though archived)
        task_refreshed = self.env['project.task'].with_context(active_test=False).browse(task_to_complete.id)
        self.assertIn(task_refreshed, po.current_stage_task_ids)
