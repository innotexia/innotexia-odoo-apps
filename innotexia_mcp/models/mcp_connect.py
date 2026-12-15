from markupsafe import Markup, escape

from odoo import _, api, fields, models


class InnotexiaMcpConnect(models.TransientModel):
    """'Connect an assistant' screen: address, ready-to-copy setups, API key, test."""

    _name = "innotexia.mcp.connect"
    _description = "Connect an AI assistant"

    url = fields.Char("MCP address", compute="_compute_connect", readonly=True)
    enabled = fields.Boolean(compute="_compute_connect")
    examples = fields.Html(compute="_compute_connect", sanitize=False)
    test_result = fields.Text(readonly=True)

    @api.depends_context("uid")
    def _compute_connect(self):
        server = self.env["innotexia.mcp.server"]
        base = server._mcp_param_base_url()
        url = "%s/mcp" % (base or "").rstrip("/")
        blocks = [
            ("Claude Code", 'claude mcp add --transport http odoo %s \\\n  --header "Authorization: Bearer YOUR_API_KEY"' % url),
            ("Claude Desktop, Cursor, VS Code (mcp.json)",
             '{\n  "mcpServers": {\n    "odoo": {\n      "type": "http",\n      "url": "%s",\n'
             '      "headers": {"Authorization": "Bearer YOUR_API_KEY"}\n    }\n  }\n}' % url),
            ("ChatGPT, Claude.ai", _("Web assistants need a sign-in (OAuth): use MCP Server Pro.")),
        ]
        html = Markup("")
        for title, code in blocks:
            html += Markup('<h5 class="mt-3">%s</h5><pre class="bg-light border rounded p-2" '
                           'style="white-space:pre-wrap">%s</pre>') % (title, escape(code))
        for rec in self:
            rec.url = url
            rec.enabled = server._mcp_param_bool("enabled")
            rec.examples = html

    def action_new_api_key(self):
        return self.env.user.api_key_wizard()

    def action_test(self):
        self.ensure_one()
        server = self.env["innotexia.mcp.server"].with_context(mcp_client="Odoo test")
        tools = server._mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        models_ = server._mcp_tool_list_models()
        self.test_result = _("OK: %(tools)s tools available to you, %(models)s models you can read.",
                             tools=len(tools), models=len(models_["models"]))
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
                "view_mode": "form", "target": "current"}
