{
    "name": "Arabic & Bilingual Reports for Community",
    "version": "18.0.1.0.0",
    "summary": "Bilingual Arabic PDF reports: invoices, quotes, orders, delivery slips, amount in words",
    "description": "See static/description/index.html",
    "author": "Innotexia",
    "website": "https://innotexia.com/support",
    "support": "support@innotexia.com",
    "license": "LGPL-3",
    "category": "Accounting",
    "price": 0,
    "currency": "EUR",
    "images": ["static/description/banner.png"],
    "depends": ["account"],
    "external_dependencies": {"python": ["num2words"]},
    "data": [
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/report_invoice.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "assets": {
        "web.report_assets_common": [
            "innotexia_report_arabic/static/src/scss/report_arabic.scss",
        ],
    },
    "installable": True,
    "application": False,
}
