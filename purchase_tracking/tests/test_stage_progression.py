from odoo.tests.common import TransactionCase


class TestStageProgression(TransactionCase):
    """Tests for stage progression logic (T-3.x)."""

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
        """T-3.1: Current stage = first stage when all tasks pending."""
        po = self._create_and_confirm_po()

        # Current stage should be Stage 1 (first by sequence)
        self.assertEqual(po.tracking_stage_id.name, 'Stage 1')

    def test_02_complete_stage1_advances_to_stage2(self):
        """T-3.2: Complete all Stage 1 tasks advances current stage to Stage 2."""
        po = self._create_and_confirm_po()

        # Find and complete Stage 1 tasks
        stage1_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 1'
        )
        for task in stage1_tasks:
            task.state = '1_done'

        # Recompute
        po.invalidate_recordset(['tracking_stage_id'])

        self.assertEqual(po.tracking_stage_id.name, 'Stage 2')

    def test_03_cancelled_task_excluded_from_completion_check(self):
        """T-3.3: Cancelled tasks don't block stage completion."""
        po = self._create_and_confirm_po()

        stage1_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 1'
        )
        # Complete one, cancel the other
        stage1_tasks[0].state = '1_done'
        stage1_tasks[1].state = '1_canceled'

        po.invalidate_recordset(['tracking_stage_id'])

        # Should advance to Stage 2
        self.assertEqual(po.tracking_stage_id.name, 'Stage 2')

    def test_04_mix_of_done_and_cancelled(self):
        """T-3.4: Mix of Done and Cancelled completes stage correctly."""
        po = self._create_and_confirm_po()

        # Complete all Stage 1 tasks (mix of done/cancelled)
        stage1_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 1'
        )
        stage1_tasks[0].state = '1_done'
        stage1_tasks[1].state = '1_canceled'

        # Complete Stage 2
        stage2_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 2'
        )
        stage2_tasks[0].state = '1_done'

        po.invalidate_recordset(['tracking_stage_id'])

        # Should be on Stage 3 now
        self.assertEqual(po.tracking_stage_id.name, 'Stage 3')

    def test_05_incomplete_middle_stage(self):
        """T-3.5: Incomplete task in middle stage = current stage is that stage."""
        po = self._create_and_confirm_po()

        # Complete all Stage 1 tasks
        stage1_tasks = po.tracking_project_id.task_ids.filtered(
            lambda t: t.stage_id.name == 'Stage 1'
        )
        for task in stage1_tasks:
            task.state = '1_done'

        # Leave Stage 2 incomplete
        po.invalidate_recordset(['tracking_stage_id'])

        # Current stage should be Stage 2
        self.assertEqual(po.tracking_stage_id.name, 'Stage 2')

    def test_06_all_complete_shows_last_stage(self):
        """When all tasks complete, current stage = last stage."""
        po = self._create_and_confirm_po()

        # Complete all tasks
        for task in po.tracking_project_id.task_ids:
            task.state = '1_done'

        po.invalidate_recordset(['tracking_stage_id'])

        # Should show last stage
        self.assertEqual(po.tracking_stage_id.name, 'Stage 3')
