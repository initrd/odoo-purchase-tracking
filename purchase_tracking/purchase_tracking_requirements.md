# Purchase Tracking Addon - Requirements Document

> **Module Name:** `purchase_tracking`  
> **Version:** 1.0  
> **Target Odoo Version:** 18.0  
> **Dependencies:** `project`, `purchase`  
> **Date:** 2026-02-03

---

## 1. Overview

This addon extends Odoo's **Purchase** and **Project** modules to provide project-style tracking for purchase orders. Each purchase order progresses through a series of defined stages, with tasks that must be completed before advancing. This enables businesses to enforce structured workflows and ensure all required steps are completed before goods are received.

---

## 2. Business Requirements

### 2.1 Problem Statement

In our business, orders placed with suppliers require a series of tasks to be completed across multiple stages before goods can be received. Currently, there is no integrated way to:

- Track the progress of each order through defined stages
- Enforce task completion before stage advancement
- Block goods receipt until all tasks are completed

### 2.2 Solution Summary

A Kanban-style project tracking system integrated directly into the Purchase Order workflow. Any standard project can be marked as a "Purchase Tracking Template" via a checkbox, and these templates define the stages and tasks which are automatically instantiated when a purchase order is confirmed.

---

## 3. Functional Requirements

### 3.1 Template Projects

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-3.1.1 | Any `project.project` record shall have a boolean checkbox **"Use for Purchase Tracking"** | Must |
| FR-3.1.2 | Projects marked as tracking templates shall appear in the RFQ template dropdown | Must |
| FR-3.1.3 | Template Projects shall contain pre-defined **Stages** (user-defined, typically 4 stages) | Must |
| FR-3.1.4 | Each Stage shall contain one or more **Tasks** with optional **Subtasks** | Must |
| FR-3.1.5 | Templates shall be reusable across multiple purchase orders | Must |

### 3.2 RFQ / Purchase Order Integration

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-3.2.1 | RFQ form shall include a **mandatory** field to select a Purchase Tracking Template | Must |
| FR-3.2.2 | RFQ cannot be confirmed without selecting a template | Must |
| FR-3.2.3 | Upon PO confirmation, the selected template shall be duplicated as a new project | Must |
| FR-3.2.4 | The duplicated project's name shall be the **PO Number** (e.g., `PO00123`) | Must |
| FR-3.2.5 | The PO shall be linked to the created project via a Many2one relationship | Must |
| FR-3.2.6 | Tasks in the duplicated project shall be linked back to the PO | Should |

### 3.3 Purchase Order Tracking Tab

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-3.3.1 | PO form shall have a new **"Tracking"** tab adjacent to Products and other info tabs | Must |
| FR-3.3.2 | The Tracking tab shall display a **status bar** at the top showing all stages | Must |
| FR-3.3.3 | The current stage shall be highlighted in the status bar | Must |
| FR-3.3.4 | Below the status bar, tasks from the **current stage** shall be displayed in a **list/form view** | Must |
| FR-3.3.5 | Users shall be able to view tasks from other stages (collapsed or via navigation) | Should |
| FR-3.3.6 | Each task row shall display: Task Name, Assigned User, Status, Due Date | Must |
| FR-3.3.7 | Users shall be able to **change task state** directly from the tracking view | Must |
| FR-3.3.8 | Subtasks shall be expandable/viewable within parent tasks | Should |

### 3.4 Stage Progression

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-3.4.1 | Tasks in a stage must be completed before tasks in the next stage can be started | Must |
| FR-3.4.2 | The status bar shall allow clicking to advance to the next stage (subject to validation) | Should |
| FR-3.4.3 | System shall validate all current stage tasks are complete before stage advancement | Must |
| FR-3.4.4 | Clear visual indication shall be shown when a stage is blocked vs. available | Should |

### 3.5 Receive Products Button Blocking

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-3.5.1 | The **"Receive Products"** button on PO shall be **disabled/hidden** until all tasks across all stages are completed | Must |
| FR-3.5.2 | A tooltip or message shall indicate why the button is blocked | Should |
| FR-3.5.3 | Once all tasks are complete, the button shall become active | Must |

---

## 4. Part Two: Manager Approval for Stage Transitions

### 4.1 Approval Workflow

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-4.1.1 | Moving to the **next stage** shall require **Manager Approval** | Must |
| FR-4.1.2 | When all tasks in a stage are complete, a **"Request Approval"** button shall appear | Must |
| FR-4.1.3 | Clicking "Request Approval" shall notify managers via Odoo's default notification system | Must |
| FR-4.1.4 | **Any user in the Manager group** can approve the stage transition | Must |
| FR-4.1.5 | Managers shall be able to **Approve** or **Reject** the stage transition | Must |
| FR-4.1.6 | On rejection, manager shall provide a reason, and relevant users shall be notified | Should |
| FR-4.1.7 | On approval, the project automatically advances to the next stage | Must |

### 4.2 Partial Receipts (Part 2 Scope)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-4.2.1 | System shall handle partial goods receipts while tracking is in progress | Should |
| FR-4.2.2 | Partial receipt behavior to be defined based on business rules | Should |
| FR-4.2.3 | Full receipt shall still require all tracking tasks to be complete | Must |

### 4.2 Approval Tracking

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-4.2.4 | Approval history shall be logged (who approved, when, any comments) | Should |
| FR-4.2.5 | Approval history shall be visible in the Tracking tab | Should |

---

## 5. Non-Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| NFR-5.1 | Module shall be compatible with **Odoo 18.0** | Must |
| NFR-5.2 | Performance: Tracking view shall load within 2 seconds for POs with up to 50 tasks | Should |
| NFR-5.3 | Security: Only users with purchase access shall view tracking information | Must |
| NFR-5.4 | Security: Only designated managers shall approve stage transitions | Must |
| NFR-5.5 | Module shall follow Odoo development best practices and coding standards | Must |

---

## 6. User Interface Mockups

### 6.1 Tracking Tab Layout (Conceptual)

```
┌─────────────────────────────────────────────────────────────────────────┐
│  Purchase Order: PO00123                                                │
├─────────────────────────────────────────────────────────────────────────┤
│  [Products]  [Other Info]  [📋 Tracking]                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ══════════════════════════ STATUS BAR ═══════════════════════════════  │
│  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐                  │
│  │ Stage 1 │──▶│ Stage 2 │──▶│ Stage 3 │──▶│ Stage 4 │                  │
│  │   ✓     │   │ CURRENT │   │         │   │         │                  │
│  └─────────┘   └─────────┘   └─────────┘   └─────────┘                  │
│                                                                         │
│  ────────────────────── CURRENT STAGE TASKS ──────────────────────────  │
│                                                                         │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │ ☐ Task 2.1 - Verify supplier documents      │ John  │ In Progress │  │
│  │   └─ ☑ Subtask 2.1.1 - Check invoice        │       │ Done        │  │
│  │   └─ ☐ Subtask 2.1.2 - Verify quantities    │       │ To Do       │  │
│  ├───────────────────────────────────────────────────────────────────┤  │
│  │ ☐ Task 2.2 - Quality check approval         │ Sarah │ To Do       │  │
│  ├───────────────────────────────────────────────────────────────────┤  │
│  │ ☐ Task 2.3 - Update inventory records       │ Mike  │ To Do       │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  [Request Stage Approval]  (appears when all tasks complete)            │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 6.2 Receive Products Button States

```
When tasks incomplete:    [Receive Products] (grayed out, tooltip: "Complete all tracking tasks first")
When tasks complete:      [Receive Products] (active, clickable)
```

---

## 7. Data Model Overview

### 7.1 Extended Models

| Model | Extension Type | Description |
|-------|----------------|-------------|
| `purchase.order` | Extend | Add template selection, project link, computed tracking fields |
| `project.project` | Extend | Add flag for "is_purchase_template", link to PO |
| `project.task` | Extend | Add purchase-specific fields if needed |

### 7.2 New Models (if required)

| Model | Description |
|-------|-------------|
| `purchase.tracking.stage.approval` | Store approval requests and history |

### 7.3 Key Fields

#### On `purchase.order`:
- `tracking_template_id` (Many2one → project.project): Selected template
- `tracking_project_id` (Many2one → project.project): Created project instance
- `tracking_stage_id` (Many2one → project.task.type): Current stage (computed)
- `all_tasks_complete` (Boolean, computed): For button visibility
- `can_receive_products` (Boolean, computed): Controls Receive button

#### On `project.project`:
- `is_purchase_template` (Boolean): Marks project as a template
- `purchase_order_id` (Many2one → purchase.order): Link back to PO

---

## 8. Workflow Diagrams

### 8.1 Purchase Order Tracking Flow

```mermaid
flowchart TD
    A[Create RFQ] --> B[Select Template - Required]
    B --> C[Confirm PO]
    C --> D[Duplicate Template as Project]
    D --> E[Link Project to PO]
    E --> F[Start Stage 1 Tasks]
    F --> G{All Stage Tasks Complete?}
    G -->|No| F
    G -->|Yes| H[Request Manager Approval]
    H --> I{Approved?}
    I -->|No| J[Review & Fix]
    J --> F
    I -->|Yes| K{Final Stage?}
    K -->|No| L[Advance to Next Stage]
    L --> F
    K -->|Yes| M[Enable Receive Products]
    M --> N[Receive Products]
```

---

## 9. Acceptance Criteria

### 9.1 Template Management
- [ ] User can create a template project with 4 stages and associated tasks
- [ ] Templates appear in the RFQ template selection dropdown

### 9.2 RFQ/PO Integration
- [ ] Confirming a PO with a selected template creates a linked project
- [ ] Project name matches the PO number
- [ ] Project stages and tasks are copied from the template

### 9.3 Tracking Tab
- [ ] Tracking tab appears on confirmed POs with linked projects
- [ ] Status bar displays all stages with current stage highlighted
- [ ] Current stage tasks are displayed in list format
- [ ] Task states can be changed from the tracking view

### 9.4 Stage Progression
- [ ] Cannot start next-stage tasks until current stage is complete
- [ ] Visual feedback when stage advancement is blocked

### 9.5 Receive Products Blocking
- [ ] Receive Products button is disabled when tasks remain incomplete
- [ ] Button becomes active when all tasks are complete

### 9.6 Manager Approval (Part 2)
- [ ] Request Approval button appears when stage tasks are complete
- [ ] Managers receive notification for approval requests
- [ ] Managers can approve or reject with comments
- [ ] Approval advances to next stage; rejection notifies users

---

## 10. Unit Testing Requirements

Comprehensive unit tests are **mandatory** for this module. Tests must cover:

### 10.1 Template Management Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-1.1 | Create project with `is_purchase_template=True` | Project appears in RFQ template dropdown |
| T-1.2 | Create project with `is_purchase_template=False` | Project does NOT appear in dropdown |
| T-1.3 | Toggle template flag on existing project | Dropdown updates accordingly |

### 10.2 RFQ/PO Integration Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-2.1 | Confirm RFQ without template selected | Validation error raised |
| T-2.2 | Confirm RFQ with template selected | PO created, project duplicated |
| T-2.3 | Verify project name after confirmation | Project name = PO number |
| T-2.4 | Verify project-PO linkage | `project.purchase_order_id` = PO |
| T-2.5 | Verify tasks are duplicated | All template tasks exist in new project |
| T-2.6 | Verify stages are duplicated | All template stages exist in new project |
| T-2.7 | Verify task assignment | Tasks assigned to PO requester |

### 10.3 Stage Progression Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-3.1 | Compute current stage (all tasks pending) | Returns first stage |
| T-3.2 | Complete all Stage 1 tasks | Current stage advances to Stage 2 |
| T-3.3 | Mark task as Cancelled | Task excluded from completion check |
| T-3.4 | Mix of Done and Cancelled tasks | Stage completes correctly |
| T-3.5 | Incomplete task in middle stage | Current stage = that stage |

### 10.4 Receive Products Blocking Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-4.1 | Check `can_receive_products` with pending tasks | Returns `False` |
| T-4.2 | Complete all tasks in all stages | `can_receive_products` = `True` |
| T-4.3 | All tasks Done or Cancelled | `can_receive_products` = `True` |
| T-4.4 | Attempt to receive with incomplete tasks | Action blocked / error raised |

### 10.5 Manager Approval Tests (Part 2)

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-5.1 | Request approval with incomplete tasks | Error raised |
| T-5.2 | Request approval with all tasks complete | Approval request created |
| T-5.3 | Manager approves stage transition | Stage advances |
| T-5.4 | Manager rejects stage transition | Stage remains, users notified |
| T-5.5 | Non-manager attempts approval | Permission denied |
| T-5.6 | Approval history logged | Record created with user/timestamp |

### 10.6 PO Lifecycle Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-6.1 | Cancel PO with tracking project | Project marked as cancelled |
| T-6.2 | Modify template after PO created | Existing PO project unchanged |

### 10.7 Multi-Company Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-7.1 | Template in Company A | Not visible in Company B |
| T-7.2 | PO in Company A uses correct template | Template matches company |

### 10.8 Access Control Tests

| Test ID | Test Case | Expected Result |
|---------|-----------|----------------|
| T-8.1 | Assigned user completes own task | Allowed |
| T-8.2 | Non-assigned user completes task | Denied |
| T-8.3 | Purchase Manager approves stage | Allowed |
| T-8.4 | Regular user approves stage | Denied |

---

## 11. Resolved Decisions

| Question | Decision |
|----------|----------|
| Odoo Version | **18.0** |
| Number of Stages | **Any number** (user-defined per template) |
| Stage Names | **User-defined** (no predefined names) |
| Task Assignment | **Assigned to PO requester** or optionally a Purchase Manager |
| Task States | **Standard Odoo 18 task states** (In Progress, Done, etc.) |
| Task Due Dates | **Manual / No automatic due dates** |
| PO Cancellation | **Keep project but mark as cancelled** |
| Template Modification | **No effect on existing POs** (they are duplicates) |
| Task Completion Access | **Only assigned user** can mark task complete |
| Manager Group | **`purchase.group_purchase_manager`** |
| Vendor-specific Templates | **No** (user manages manually) |
| Templates per PO | **Single template** per PO |

---

## 12. Sample Workflow Data

Based on real business requirements, here is a sample 4-stage workflow:

### Stage 1: PO Made
| Task | Description |
|------|-------------|
| Advance | Process advance payment |
| Artwork | Finalize product artwork |
| Shipping Label | Prepare shipping labels |
| Shipping Instructions | Send shipping instructions to supplier |
| TAT | Confirm turnaround time |

### Stage 2: Order Processed
| Task | Description |
|------|-------------|
| Proof of Branding | Verify branding samples |
| Proof of Box | Approve box design |
| Proof of Manual | Approve user manual |
| Proof of Accessories | Verify accessories |
| Packing Details | Confirm packing specifications |
| Lot Barcode | Generate/verify lot barcodes |
| Quantity Check | Pre-shipment quantity verification |
| Quality Check | Pre-shipment quality inspection |

### Stage 3: Order Ready
| Task | Description |
|------|-------------|
| Balance Payment | Process remaining payment |
| Final Packing List | Receive and verify packing list |
| W/H Address | Confirm warehouse address |
| Track to W/H | Track shipment to warehouse |
| W/H to Ship | Coordinate warehouse to shipping |
| Container Details | Record container information |
| Billing Details | Verify billing documentation |
| Customs Tracking | Track customs processing |
| Customs Docking | Monitor customs docking |
| Customs Clearance | Complete customs clearance |
| B'lore Dispatch/Receive | Local dispatch handling |
| Local Billing | Process local billing |
| Penalty | Record any penalties if applicable |

### Stage 4: Goods Received
| Task | Description |
|------|-------------|
| Purchase Bill | Process purchase bill |
| Quantity Check | Final quantity verification |
| Color Check | Color/appearance verification |
| Final Details Check | Final specifications check |
| W/H Inward | Complete warehouse inward entry |

---

## 13. Implementation Approach Analysis

Two architectural approaches are being considered:

### Option A: Single Parent Task with Subtasks

```
Project: PO00123
└── Master Task (moves between stages)
    ├── Subtask: Advance (Stage: PO Made)
    ├── Subtask: Artwork (Stage: PO Made)
    ├── Subtask: Proof of Branding (Stage: Order Processed)
    └── ... (all tasks as subtasks)
```

**How it works:**
- One "master" task that represents the PO tracking
- All actual work items are subtasks with a `stage_id` field
- Master task's stage = current project stage
- Move master task to advance stages
- Filter subtasks by stage in the Tracking tab view

**Pros:**
- Single task to track overall progress
- Clear visual representation in standard project Kanban
- Easy to see "where is this PO" at a glance

**Cons:**
- Subtasks in Odoo 18 inherit parent's stage by default (need customization)
- Less intuitive for users familiar with standard project structure
- Custom logic needed to associate subtasks with specific stages

---

### Option B: Multiple Tasks Per Stage

```
Project: PO00123
├── Stage: PO Made
│   ├── Task: Advance
│   ├── Task: Artwork
│   └── Task: Shipping Label
├── Stage: Order Processed
│   ├── Task: Proof of Branding
│   └── Task: Quality Check
└── ...
```

**How it works:**
- Each stage contains its own tasks
- Current stage = **first stage with any incomplete tasks** (computed)
- Tasks belong to stages via `stage_id` (standard Odoo behavior)
- No parent/subtask hierarchy (unless a task needs its own subtasks)

**Pros:**
- Uses standard Odoo project/task structure
- Natural fit with Kanban view
- Current stage is easily computed
- No special stage-assignment logic for subtasks

**Cons:**
- "Current stage" must be computed, not a single moveable item
- Requires clear UI to show which stage is "active"

---

### Recommended: **Option B (Multiple Tasks Per Stage)**

**Rationale:**
1. Aligns with standard Odoo 18 project behavior
2. Tasks naturally belong to stages via `stage_id`
3. Current stage computation is straightforward:
   - Order stages by sequence
   - Current stage = first stage where any task is not "Done"
4. Simpler to implement and maintain
5. If individual tasks need breakdowns, subtasks can still be used within that task

**Stage Progression Logic:**
```python
current_stage = first stage (by sequence) where:
    any task in that stage has state != 'done' (1_done in Odoo 18)
```

---

## 14. Resolved Decisions (Final)

All open questions have been resolved:

| Topic | Decision |
|-------|----------|
| Task structure | All items are **leaf tasks** (no subtasks needed) |
| Stage ordering | Use **Kanban drag-drop** (sets `sequence` field automatically) |
| Task completion order | **Any order** within a stage |
| Previous stage modification | **Allowed** (users can modify completed stages) |
| Progress indicators | **Either approach acceptable** (implement as "X/Y tasks done") |
| Optional/skippable tasks | Use **Cancelled state** to skip tasks |
| Template duplication | **Copy everything** using Odoo's `copy()` method |
| Multi-company | **Yes**, must support multi-company environment |

### Technical Notes

**Template Duplication:**
```python
# Odoo's built-in copy() method duplicates records and One2many relations
new_project = template_project.copy({
    'name': purchase_order.name,  # e.g., "PO00123"
    'is_purchase_template': False,
    'purchase_order_id': purchase_order.id,
})
```

**Optional Task Handling:**
- Tasks that don't apply can be marked as "Cancelled" state
- Cancelled tasks don't block stage completion
- Completion check: `all tasks in stage are Done OR Cancelled`

---

## 15. Future Enhancements (Out of Scope)

- Dashboard view showing all POs and their tracking progress
- Automated task assignment based on rules
- SLA/deadline tracking with alerts
- Integration with quality control module
- Reporting and analytics on stage completion times
- Vendor-specific default templates


