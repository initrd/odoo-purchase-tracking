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
    'depends': ['project', 'purchase', 'purchase_stock', 'project_purchase'],
    'data': [
        'security/ir.model.access.csv',
        'security/security.xml',
        'views/project_views.xml',
        'views/purchase_views.xml',
    ],
    'demo': [
        'demo/demo_data.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
