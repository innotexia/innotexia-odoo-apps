{
    "name": "Mobile Barcode Scanner",
    "version": "18.0.1.0.5",
    "summary": "Barcode scanner with the phone camera: receipts, deliveries, inventory counts, product lookup",
    "description": "See static/description/index.html",
    "author": "Innotexia",
    "website": "https://innotexia.com/support",
    "support": "support@innotexia.com",
    "license": "LGPL-3",
    "category": "Inventory",
    "price": 0,
    "currency": "EUR",
    "images": ["static/description/banner.png"],
    "depends": ["stock", "barcodes"],
    "data": [
        "security/innotexia_barcode_mobile_security.xml",
        "security/ir.model.access.csv",
        "views/menus.xml",
        "views/stock_picking_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "innotexia_barcode_mobile/static/src/barcode_mobile/**/*",
        ],
        "web.assets_tests": [
            "innotexia_barcode_mobile/static/tests/tours/**/*",
        ],
    },
    "installable": True,
    "application": True,
}
