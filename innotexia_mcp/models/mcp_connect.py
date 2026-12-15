from markupsafe import Markup, escape

from odoo import _, api, fields, models


class InnotexiaMcpConnect(models.TransientModel):
    """'Connect an assistant' screen: address, ready-to-copy setups, API key, test."""

    _name = "innotexia.mcp.connect"
    _description = "Connect an AI assistant"

    # Plain fields filled by default_get: computed fields are not evaluated on a new (unsaved) screen.
    url = fields.Char("MCP address", readonly=True, default=lambda self: self._default_url())
    enabled = fields.Boolean(readonly=True, default=lambda self: self.env["innotexia.mcp.server"]._mcp_param_bool("enabled"))
    examples = fields.Html(readonly=True, sanitize=False, default=lambda self: self._default_examples())
    test_result = fields.Text(readonly=True)

    @api.model
    def _default_url(self):
        return "%s/mcp" % (self.env["innotexia.mcp.server"]._mcp_param_base_url() or "").rstrip("/")

    @api.model
    def _default_examples(self):
        url = self._default_url()
        blocks = [
            ("Claude Code", 'claude mcp add --transport http odoo %s \\\n  --header "Authorization: Bearer YOUR_API_KEY"' % url),
            ("Claude Desktop, Cursor, VS Code (mcp.json)",
             '{\n  "mcpServers": {\n    "odoo": {\n      "type": "http",\n      "url": "%s",\n'
             '      "headers": {"Authorization": "Bearer YOUR_API_KEY"}\n    }\n  }\n}' % url),
            ("ChatGPT, Claude.ai", _("Web assistants need a sign-in (OAuth): use MCP Server Pro.")),
        ]
        html = Markup("")
        for title, code in blocks:
            html += Markup('<h5 class="mt-3">%s</h5><pre dir="ltr" class="bg-light border rounded p-2 text-start" '
                           'style="white-space:pre-wrap">%s</pre>') % (title, escape(code))
        return html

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
