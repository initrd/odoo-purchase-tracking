# Purchase Tracking Addon - Implementation Plan

> **Module:** `purchase_tracking`  
> **Target:** Odoo 18.0  
> **Date:** 2026-02-03

---

## User Review Required

> [!IMPORTANT]
> **Workspace Location**: Where should the module be created?
> - Option A: `/Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/`
> - Option B: A different location you specify

> [!NOTE]
> This plan assumes a standard Odoo 18 development environment with `project` and `purchase` modules installed.

---

## Proposed Changes

### Module Structure

```
purchase_tracking/
├── __init__.py
├── __manifest__.py
├── models/
│   ├── __init__.py
│   ├── project_project.py      # Template checkbox
│   ├── project_task.py         # Task extensions
│   └── purchase_order.py       # Template field, duplication logic
├── views/
│   ├── project_views.xml       # Template checkbox on project form
│   ├── purchase_views.xml      # Tracking tab, status bar
│   └── menu.xml                # Menu items (if needed)
├── security/
│   ├── ir.model.access.csv     # Access rights
│   └── security.xml            # Record rules (multi-company)
├── data/
│   └── data.xml                # Default data (if needed)
└── tests/
    ├── __init__.py
    ├── test_template_management.py
    ├── test_po_integration.py
    ├── test_stage_progression.py
    ├── test_receive_products.py
    ├── test_access_control.py
    └── test_multicompany.py
```

---

## Part 1: Core Tracking Implementation

### Component 1: Module Skeleton

#### [NEW] [\_\_manifest\_\_.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/__manifest__.py)

```python
{
    'name': 'Purchase Tracking',
    'version': '18.0.1.0.0',
    'category': 'Purchases',
    'summary': 'Project-style tracking for Purchase Orders',
    'description': """
        Track purchase orders through configurable stages with tasks.
        - Template projects for tracking workflows
        - Automatic project creation on PO confirmation
        - Stage progression with task completion
        - Receive Products blocking until all tasks complete
    """,
    'author': 'Your Company',
    'depends': ['project', 'purchase'],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/project_views.xml',
        'views/purchase_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
```

---

### Component 2: Project Model Extension

#### [NEW] [models/project_project.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/models/project_project.py)

**Purpose:** Add "Use for Purchase Tracking" checkbox to projects.

```python
from odoo import api, fields, models

class ProjectProject(models.Model):
    _inherit = 'project.project'

    # Template flag
    is_purchase_tracking_template = fields.Boolean(
        string='Use for Purchase Tracking',
        default=False,
        help='If checked, this project can be used as a template for purchase order tracking.',
    )
    
    # Link to purchase order (for duplicated projects)
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Purchase Order',
        readonly=True,
        ondelete='set null',
    )
    
    # Computed: Is this a tracking project (not template)?
    is_purchase_tracking = fields.Boolean(
        compute='_compute_is_purchase_tracking',
        store=True,
    )
    
    @api.depends('purchase_order_id')
    def _compute_is_purchase_tracking(self):
        for project in self:
            project.is_purchase_tracking = bool(project.purchase_order_id)
```

---

### Component 3: Purchase Order Model Extension

#### [NEW] [models/purchase_order.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/models/purchase_order.py)

**Purpose:** Add template selection, project link, and duplication logic.

```python
from odoo import api, fields, models
from odoo.exceptions import ValidationError

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # Template selection (mandatory)
    tracking_template_id = fields.Many2one(
        'project.project',
        string='Tracking Template',
        domain=[('is_purchase_tracking_template', '=', True)],
        required=True,
        states={'purchase': [('readonly', True)], 'done': [('readonly', True)]},
        help='Select a project template for tracking this purchase order.',
    )
    
    # Link to created tracking project
    tracking_project_id = fields.Many2one(
        'project.project',
        string='Tracking Project',
        readonly=True,
        copy=False,
    )
    
    # Computed: Current tracking stage
    tracking_stage_id = fields.Many2one(
        'project.task.type',
        string='Current Stage',
        compute='_compute_tracking_stage',
        store=True,
    )
    
    # Computed: All tasks complete?
    all_tracking_tasks_complete = fields.Boolean(
        compute='_compute_tracking_tasks_complete',
        store=True,
    )
    
    # Computed: Can receive products?
    can_receive_products = fields.Boolean(
        compute='_compute_can_receive_products',
    )
    
    # Related: Tracking tasks (for embedded view)
    tracking_task_ids = fields.One2many(
        related='tracking_project_id.task_ids',
        string='Tracking Tasks',
    )

    @api.depends('tracking_project_id.task_ids.stage_id', 
                 'tracking_project_id.task_ids.state')
    def _compute_tracking_stage(self):
        """Current stage = first stage with any incomplete task."""
        for po in self:
            if not po.tracking_project_id:
                po.tracking_stage_id = False
                continue
            
            # Get all stages ordered by sequence
            stages = po.tracking_project_id.type_ids.sorted('sequence')
            current_stage = False
            
            for stage in stages:
                tasks_in_stage = po.tracking_project_id.task_ids.filtered(
                    lambda t: t.stage_id == stage
                )
                # Check if any task is not Done and not Cancelled
                incomplete = tasks_in_stage.filtered(
                    lambda t: t.state not in ('1_done', '1_canceled')
                )
                if incomplete:
                    current_stage = stage
                    break
            
            # If all complete, use last stage
            if not current_stage and stages:
                current_stage = stages[-1]
            
            po.tracking_stage_id = current_stage

    @api.depends('tracking_project_id.task_ids.state')
    def _compute_tracking_tasks_complete(self):
        """Check if all tasks are Done or Cancelled."""
        for po in self:
            if not po.tracking_project_id:
                po.all_tracking_tasks_complete = False
                continue
            
            tasks = po.tracking_project_id.task_ids
            if not tasks:
                po.all_tracking_tasks_complete = True
            else:
                # All tasks must be Done or Cancelled
                po.all_tracking_tasks_complete = all(
                    t.state in ('1_done', '1_canceled') for t in tasks
                )

    @api.depends('all_tracking_tasks_complete', 'tracking_project_id')
    def _compute_can_receive_products(self):
        """Can receive products only when all tracking tasks are complete."""
        for po in self:
            if not po.tracking_project_id:
                # No tracking project = normal PO flow
                po.can_receive_products = True
            else:
                po.can_receive_products = po.all_tracking_tasks_complete

    def button_confirm(self):
        """Override to duplicate template project on PO confirmation."""
        for po in self:
            if po.tracking_template_id and not po.tracking_project_id:
                # Duplicate the template
                new_project = po.tracking_template_id.copy({
                    'name': po.name,
                    'is_purchase_tracking_template': False,
                    'purchase_order_id': po.id,
                })
                po.tracking_project_id = new_project
                
                # Assign all tasks to the PO requester
                for task in new_project.task_ids:
                    task.user_ids = [(6, 0, [po.user_id.id])]
        
        return super().button_confirm()

    def button_cancel(self):
        """Mark tracking project as cancelled when PO is cancelled."""
        res = super().button_cancel()
        for po in self:
            if po.tracking_project_id:
                # Mark project as archived/cancelled
                po.tracking_project_id.active = False
        return res
```

---

### Component 4: Task Model Extension

#### [NEW] [models/project_task.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/models/project_task.py)

**Purpose:** Add access control for task completion.

```python
from odoo import api, fields, models
from odoo.exceptions import AccessError

class ProjectTask(models.Model):
    _inherit = 'project.task'
    
    # Link to purchase order (via project)
    purchase_order_id = fields.Many2one(
        related='project_id.purchase_order_id',
        store=True,
        string='Related PO',
    )
    
    def write(self, vals):
        """Restrict task state changes to assigned user only."""
        if 'state' in vals:
            for task in self:
                # Only check for tracking tasks
                if task.project_id.purchase_order_id:
                    # Allow if user is assigned or is a manager
                    if (self.env.user not in task.user_ids and 
                        not self.env.user.has_group('purchase.group_purchase_manager')):
                        raise AccessError(
                            "Only the assigned user or a Purchase Manager can "
                            "change the state of this task."
                        )
        return super().write(vals)
```

---

### Component 5: Views

#### [NEW] [views/project_views.xml](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/views/project_views.xml)

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <!-- Add checkbox to project form -->
    <record id="view_project_form_inherit_purchase_tracking" model="ir.ui.view">
        <field name="name">project.project.form.inherit.purchase.tracking</field>
        <field name="model">project.project</field>
        <field name="inherit_id" ref="project.edit_project"/>
        <field name="arch" type="xml">
            <xpath expr="//field[@name='partner_id']" position="after">
                <field name="is_purchase_tracking_template" 
                       widget="boolean_toggle"
                       invisible="purchase_order_id"/>
                <field name="purchase_order_id" 
                       readonly="1" 
                       invisible="not purchase_order_id"/>
            </xpath>
        </field>
    </record>

    <!-- Filter for template projects -->
    <record id="view_project_search_inherit_purchase_tracking" model="ir.ui.view">
        <field name="name">project.project.search.inherit.purchase.tracking</field>
        <field name="model">project.project</field>
        <field name="inherit_id" ref="project.view_project_project_filter"/>
        <field name="arch" type="xml">
            <xpath expr="//filter[@name='my_projects']" position="after">
                <separator/>
                <filter name="purchase_templates" 
                        string="Purchase Tracking Templates"
                        domain="[('is_purchase_tracking_template', '=', True)]"/>
                <filter name="purchase_tracking_projects" 
                        string="Purchase Tracking Projects"
                        domain="[('purchase_order_id', '!=', False)]"/>
            </xpath>
        </field>
    </record>
</odoo>
```

#### [NEW] [views/purchase_views.xml](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/views/purchase_views.xml)

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <!-- Extend Purchase Order form -->
    <record id="purchase_order_form_inherit_tracking" model="ir.ui.view">
        <field name="name">purchase.order.form.inherit.tracking</field>
        <field name="model">purchase.order</field>
        <field name="inherit_id" ref="purchase.purchase_order_form"/>
        <field name="arch" type="xml">
            
            <!-- Add template selection to header area -->
            <xpath expr="//field[@name='partner_id']" position="after">
                <field name="tracking_template_id" 
                       options="{'no_create': True}"
                       required="state == 'draft'"/>
            </xpath>
            
            <!-- Add Tracking tab after order_line -->
            <xpath expr="//page[@name='purchase_delivery_invoice']" position="after">
                <page string="Tracking" name="tracking" 
                      invisible="not tracking_project_id">
                    
                    <!-- Stage Status Bar -->
                    <field name="tracking_stage_id" widget="statusbar"
                           options="{'clickable': '0'}"
                           domain="[('project_ids', 'in', tracking_project_id)]"/>
                    
                    <!-- Progress info -->
                    <group>
                        <group>
                            <field name="all_tracking_tasks_complete" 
                                   widget="boolean_toggle" readonly="1"/>
                        </group>
                        <group>
                            <field name="tracking_project_id" 
                                   readonly="1"
                                   options="{'no_open': False}"/>
                        </group>
                    </group>
                    
                    <!-- Tasks list grouped by stage -->
                    <field name="tracking_task_ids" 
                           context="{'default_project_id': tracking_project_id}">
                        <tree editable="bottom" 
                              decoration-success="state == '1_done'"
                              decoration-muted="state == '1_canceled'">
                            <field name="stage_id" readonly="1"/>
                            <field name="name" readonly="1"/>
                            <field name="user_ids" widget="many2many_tags"/>
                            <field name="state" widget="project_task_state_selection"/>
                        </tree>
                    </field>
                </page>
            </xpath>
            
            <!-- Modify Receive Products button visibility -->
            <xpath expr="//button[@name='action_view_picking']" position="attributes">
                <attribute name="invisible">
                    state != 'purchase' or not can_receive_products
                </attribute>
            </xpath>
            
            <!-- Add message when receive is blocked -->
            <xpath expr="//button[@name='action_view_picking']" position="after">
                <span class="text-warning ms-2" 
                      invisible="can_receive_products or state != 'purchase'">
                    <i class="fa fa-exclamation-triangle"/> 
                    Complete all tracking tasks to receive products
                </span>
            </xpath>
            
        </field>
    </record>
</odoo>
```

---

### Component 6: Security

#### [NEW] [security/ir.model.access.csv](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/security/ir.model.access.csv)

```csv
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_project_purchase_user,project.project.purchase.user,project.model_project_project,purchase.group_purchase_user,1,0,0,0
access_project_task_purchase_user,project.task.purchase.user,project.model_project_task,purchase.group_purchase_user,1,1,0,0
```

#### [NEW] [security/security.xml](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/security/security.xml)

```xml
<?xml version="1.0" encoding="utf-8"?>
<odoo>
    <!-- Multi-company rule for tracking projects -->
    <record id="rule_project_tracking_company" model="ir.rule">
        <field name="name">Purchase Tracking Project: company rule</field>
        <field name="model_id" ref="project.model_project_project"/>
        <field name="domain_force">
            ['|', 
             ('company_id', '=', False), 
             ('company_id', 'in', company_ids)]
        </field>
    </record>
</odoo>
```

---

## Part 2: Manager Approval (To be detailed after Part 1)

### Overview

Part 2 will add:
- `purchase.tracking.approval` model for approval requests
- Request Approval button on tracking tab
- Approval/Rejection workflow with notifications
- Approval history display
- Partial receipt handling

> [!NOTE]
> Detailed Part 2 implementation will be created after Part 1 is complete and tested.

---

## Verification Plan

### Automated Tests (Remote Server)

Tests will be run on a remote Odoo server using the `/remote-odoo-test` workflow.

#### Setup Requirements

Before running tests, you'll need:
- Remote server IP/hostname
- SSH user with access
- Remote addons path
- Odoo config file path
- Test database name

#### Sync and Test Commands

**Step 1: Sync module to remote server**
```bash
rsync -avz --delete \
  /Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/ \
  ${SSH_USER}@${REMOTE_HOST}:${REMOTE_ADDONS_PATH}/purchase_tracking/
```

**Step 2: Run all tests**
```bash
ssh ${SSH_USER}@${REMOTE_HOST} "
  cd /opt/odoo && \
  ./odoo-bin -c ${ODOO_CONF} -d ${TEST_DB} \
    --test-enable --stop-after-init \
    -i purchase_tracking \
    2>&1 | tee /tmp/odoo_test_output.log
"
```

**Step 3: Run specific test file**
```bash
ssh ${SSH_USER}@${REMOTE_HOST} "
  cd /opt/odoo && \
  ./odoo-bin -c ${ODOO_CONF} -d ${TEST_DB} \
    --test-enable --stop-after-init \
    --test-file ${REMOTE_ADDONS_PATH}/purchase_tracking/tests/test_po_integration.py
"
```

> [!TIP]
> Use the `/remote-odoo-test` workflow for guided execution of these commands.

#### [NEW] [tests/test_template_management.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/tests/test_template_management.py)

```python
from odoo.tests.common import TransactionCase


class TestTemplateManagement(TransactionCase):
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        
    def test_template_flag_creates_template(self):
        """T-1.1: Project with flag appears in template dropdown."""
        project = self.Project.create({
            'name': 'Test Template',
            'is_purchase_tracking_template': True,
        })
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertIn(project, templates)
    
    def test_non_template_not_in_dropdown(self):
        """T-1.2: Project without flag does NOT appear."""
        project = self.Project.create({
            'name': 'Regular Project',
            'is_purchase_tracking_template': False,
        })
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertNotIn(project, templates)
    
    def test_toggle_template_flag(self):
        """T-1.3: Toggle flag updates dropdown."""
        project = self.Project.create({
            'name': 'Toggle Test',
            'is_purchase_tracking_template': False,
        })
        project.is_purchase_tracking_template = True
        templates = self.Project.search([
            ('is_purchase_tracking_template', '=', True)
        ])
        self.assertIn(project, templates)
```

#### [NEW] [tests/test_po_integration.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/tests/test_po_integration.py)

```python
from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestPOIntegration(TransactionCase):
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Project = cls.env['project.project']
        cls.PurchaseOrder = cls.env['purchase.order']
        cls.Partner = cls.env['res.partner']
        cls.Product = cls.env['product.product']
        cls.Stage = cls.env['project.task.type']
        cls.Task = cls.env['project.task']
        
        # Create partner and product
        cls.partner = cls.Partner.create({'name': 'Test Vendor'})
        cls.product = cls.Product.create({
            'name': 'Test Product',
            'type': 'consu',
        })
        
        # Create template with stages and tasks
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
        
    def _create_po(self, template=None):
        """Helper to create a PO."""
        return self.PurchaseOrder.create({
            'partner_id': self.partner.id,
            'tracking_template_id': template.id if template else False,
            'order_line': [(0, 0, {
                'product_id': self.product.id,
                'product_qty': 1,
                'price_unit': 100,
            })],
        })
    
    def test_confirm_without_template_fails(self):
        """T-2.1: Confirm without template raises error."""
        # Template is required field, so this should fail
        with self.assertRaises(Exception):
            po = self.PurchaseOrder.create({
                'partner_id': self.partner.id,
                'order_line': [(0, 0, {
                    'product_id': self.product.id,
                    'product_qty': 1,
                    'price_unit': 100,
                })],
            })
    
    def test_confirm_creates_project(self):
        """T-2.2: Confirm with template creates project."""
        po = self._create_po(self.template)
        po.button_confirm()
        self.assertTrue(po.tracking_project_id)
    
    def test_project_name_matches_po(self):
        """T-2.3: Project name = PO number."""
        po = self._create_po(self.template)
        po.button_confirm()
        self.assertEqual(po.tracking_project_id.name, po.name)
    
    def test_project_po_linkage(self):
        """T-2.4: Project links back to PO."""
        po = self._create_po(self.template)
        po.button_confirm()
        self.assertEqual(po.tracking_project_id.purchase_order_id, po)
    
    def test_tasks_duplicated(self):
        """T-2.5: All template tasks exist in new project."""
        po = self._create_po(self.template)
        po.button_confirm()
        self.assertEqual(len(po.tracking_project_id.task_ids), 2)
    
    def test_stages_duplicated(self):
        """T-2.6: All template stages exist in new project."""
        po = self._create_po(self.template)
        po.button_confirm()
        self.assertEqual(len(po.tracking_project_id.type_ids), 2)
    
    def test_tasks_assigned_to_requester(self):
        """T-2.7: Tasks assigned to PO requester."""
        po = self._create_po(self.template)
        po.button_confirm()
        for task in po.tracking_project_id.task_ids:
            self.assertIn(po.user_id, task.user_ids)
```

#### [NEW] [tests/test_stage_progression.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/tests/test_stage_progression.py)

```python
from odoo.tests.common import TransactionCase


class TestStageProgression(TransactionCase):
    
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Similar setup as test_po_integration
        # ... (setup code)
        pass
    
    def test_initial_stage_is_first(self):
        """T-3.1: Current stage = first stage when all tasks pending."""
        # po.tracking_stage_id should be stage1
        pass
    
    def test_complete_stage1_advances_to_stage2(self):
        """T-3.2: Complete all Stage 1 tasks advances to Stage 2."""
        # Mark task1 as done, verify tracking_stage_id = stage2
        pass
    
    def test_cancelled_task_excluded(self):
        """T-3.3: Cancelled tasks don't block completion."""
        # Mark task as cancelled, verify it doesn't block
        pass
    
    def test_done_and_cancelled_mix(self):
        """T-3.4: Mix of Done/Cancelled completes stage."""
        pass
    
    def test_incomplete_middle_stage(self):
        """T-3.5: Incomplete task in middle = current stage."""
        pass
```

#### [NEW] [tests/test_receive_products.py](file:///Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/tests/test_receive_products.py)

```python
from odoo.tests.common import TransactionCase


class TestReceiveProducts(TransactionCase):
    
    def test_cannot_receive_with_pending_tasks(self):
        """T-4.1: can_receive_products = False with pending tasks."""
        pass
    
    def test_can_receive_when_all_done(self):
        """T-4.2: can_receive_products = True when all done."""
        pass
    
    def test_can_receive_with_cancelled_tasks(self):
        """T-4.3: Cancelled tasks don't block receive."""
        pass
    
    def test_receive_blocked_in_ui(self):
        """T-4.4: Button visibility test (manual or tours)."""
        pass
```

### Manual Verification

For UI testing after installation:

1. **Install Module**
   ```bash
   ./odoo-bin -c odoo.conf -d yourdb -u purchase_tracking
   ```

2. **Test Template Creation**
   - Go to Project → Projects
   - Create new project
   - Check "Use for Purchase Tracking"
   - Add stages (e.g., "Stage 1", "Stage 2")
   - Add tasks to each stage

3. **Test PO Creation**
   - Go to Purchase → RFQs → Create
   - Verify template field is required
   - Select template and confirm
   - Verify Tracking tab appears with tasks

4. **Test Stage Progression**
   - Change task states to "Done"
   - Observe status bar updating

5. **Test Receive Blocking**
   - With incomplete tasks, verify "Receive Products" is hidden/disabled
   - Complete all tasks, verify button appears

---

## Dependencies & Risks

| Risk | Mitigation |
|------|------------|
| Odoo 18 task state field changes | Verified: uses `state` with values like `1_done`, `1_canceled` |
| Template duplication may miss stages | Stages must be linked to project via `project_ids` M2M |
| Multi-company isolation | Record rules added in security.xml |

---

## Implementation Order

1. Module skeleton (`__manifest__.py`, `__init__.py`)
2. Model: `project.project` extension
3. Model: `purchase.order` extension
4. Model: `project.task` extension
5. Views: `project_views.xml`
6. Views: `purchase_views.xml`
7. Security files
8. Tests (iteratively with implementation)
