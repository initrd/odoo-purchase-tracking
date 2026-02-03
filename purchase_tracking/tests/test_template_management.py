from odoo.tests.common import TransactionCase


class TestTemplateManagement(TransactionCase):
    """Tests for purchase tracking template management (T-1.x)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']

    def test_01_template_flag_makes_project_appear_in_dropdown(self):
        """T-1.1: Project with is_purchase_tracking_template=True appears in templates."""
        project = self.Project.create({
            'name': 'Test Template',
            'is_purchase_tracking_template': True,
        })
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertIn(project, templates)

    def test_02_non_template_not_in_dropdown(self):
        """T-1.2: Project without flag does NOT appear in templates."""
        project = self.Project.create({
            'name': 'Regular Project',
            'is_purchase_tracking_template': False,
        })
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertNotIn(project, templates)

    def test_03_toggle_template_flag(self):
        """T-1.3: Toggle flag updates template visibility."""
        project = self.Project.create({
            'name': 'Toggle Test',
            'is_purchase_tracking_template': False,
        })
        # Initially not a template
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertNotIn(project, templates)

        # Toggle on
        project.is_purchase_tracking_template = True
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertIn(project, templates)

        # Toggle off
        project.is_purchase_tracking_template = False
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertNotIn(project, templates)
