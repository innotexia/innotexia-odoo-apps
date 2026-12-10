{
    "name": "AI Fields for Community",
    "version": "19.0.1.0.1",
    "summary": "Generate texts with OpenAI, Gemini, Anthropic or Ollama on any text or HTML field",
    "description": "See static/description/index.html",
    "author": "Innotexia",
    "website": "https://innotexia.com/support",
    "support": "support@innotexia.com",
    "license": "LGPL-3",
    "category": "Productivity",
    "price": 0,
    "currency": "EUR",
    "images": ["static/description/banner.png"],
    "depends": ["web", "base_setup"],
    "external_dependencies": {"python": ["requests"]},
    "data": [
        "security/innotexia_ai_fields_security.xml",
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "views/ai_template_views.xml",
        "views/ai_provider_views.xml",
        "views/ai_log_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "demo": [
        "demo/demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "innotexia_ai_fields/static/src/**/*",
        ],
        "web.assets_unit_tests": [
            "innotexia_ai_fields/static/tests/**/*",
        ],
    },
    "installable": True,
    "application": True,
}
