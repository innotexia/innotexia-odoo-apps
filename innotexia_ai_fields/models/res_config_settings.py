from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    inx_ai_daily_quota = fields.Integer(
        string="Daily generations per user",
        config_parameter="innotexia_ai_fields.daily_quota",
        help="0 = unlimited.",
    )
    inx_ai_log_retention_days = fields.Integer(
        string="Keep logs (days)",
        config_parameter="innotexia_ai_fields.log_retention_days",
        default=90,
        help="0 = keep forever.",
    )
    # Stored as a "do not store" flag: an unchecked Boolean setting deletes its parameter.
    inx_ai_log_no_content = fields.Boolean(
        string="Do not store prompts and answers in logs",
        config_parameter="innotexia_ai_fields.log_no_content",
        help="Only metadata (user, document, tokens, duration, status) is kept.",
    )
