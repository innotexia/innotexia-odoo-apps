from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    innotexia_mcp_enabled = fields.Boolean("MCP server enabled", config_parameter="innotexia_mcp.enabled")
    innotexia_mcp_allowed_origins = fields.Char(
        "Allowed origins", config_parameter="innotexia_mcp.allowed_origins",
        help="Browser origins allowed to call /mcp, comma-separated (e.g. https://app.example.com). "
             "Desktop assistants send no origin and are not affected.")
    innotexia_mcp_allow_delete = fields.Boolean("Allow deletion", config_parameter="innotexia_mcp.allow_delete")
    innotexia_mcp_max_records = fields.Integer("Records per call", config_parameter="innotexia_mcp.max_records",
                                               default=200)
    innotexia_mcp_log_days = fields.Integer("Keep the log (days)", config_parameter="innotexia_mcp.log_days",
                                            default=90)
