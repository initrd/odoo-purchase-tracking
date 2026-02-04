{
    'name': 'Purchase Tracking',
    'version': '18.0.2.0.0',
    'category': 'Purchases',
    'summary': 'Project-style tracking for Purchase Orders with Manager Approval',
    'description': """
        Track purchase orders through configurable stages with tasks.
        - Template projects for tracking workflows
        - Automatic project creation on PO confirmation
        - Stage progression with task completion
        - Receive Products blocking until all tasks complete
        - Manager approval workflow for stage transitions (Part 2)
        - Approval history and notifications
    """,
    'author': 'Your Company',
    'depends': ['project', 'purchase', 'purchase_stock', 'project_purchase', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/project_views.xml',
        'views/purchase_views.xml',
        'views/approval_views.xml',
        'data/ir_cron_data.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}

