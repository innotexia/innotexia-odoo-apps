from datetime import timedelta

from odoo import api, fields, models


class InnotexiaMcpLog(models.Model):
    """One line per tool call made by an AI assistant."""

    _name = "innotexia.mcp.log"
    _description = "MCP call"
    _order = "id desc"

    user_id = fields.Many2one("res.users", string="User", readonly=True, index=True, ondelete="cascade")
    client = fields.Char("Assistant", readonly=True, help="Name sent by the AI client (Claude, Cursor, VS Code…)")
    tool = fields.Char(readonly=True, index=True)
    kind = fields.Selection([("read", "Read"), ("create", "Create"), ("write", "Update"),
                             ("delete", "Delete"), ("post", "Chatter")], readonly=True)
    model = fields.Char(readonly=True, index=True)
    arguments = fields.Text(readonly=True)
    duration_ms = fields.Integer("Duration (ms)", readonly=True)
    record_count = fields.Integer("Records", readonly=True)
    state = fields.Selection([("done", "Done"), ("error", "Error")], readonly=True, index=True)
    error = fields.Text(readonly=True)

    @api.model
    def _cron_purge(self):
        days = self.env["innotexia.mcp.server"]._mcp_param_int("log_days", 90)
        if days > 0:
            limit = fields.Datetime.now() - timedelta(days=days)
            self.sudo().search([("create_date", "<", limit)]).unlink()
