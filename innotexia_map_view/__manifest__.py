{
    "name": "Map View for Community",
    "version": "19.0.1.0.0",
    "summary": "OpenStreetMap view for contacts and any model with an address or coordinates",
    "description": "See static/description/index.html",
    "author": "Innotexia",
    "website": "https://innotexia.com/support",
    "support": "support@innotexia.com",
    "license": "LGPL-3",
    "category": "Productivity",
    "price": 0,
    "currency": "EUR",
    "images": ["static/description/banner.png"],
    "depends": ["web", "contacts"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/innotexia_map_view_security.xml",
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/res_partner_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "assets": {
        "web.assets_backend_lazy": [
            "innotexia_map_view/static/src/**/*",
        ],
        "web.assets_unit_tests": [
            "innotexia_map_view/static/tests/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "installable": True,
    "application": True,
}
