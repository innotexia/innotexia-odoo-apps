import json

from odoo.tests import HttpCase, tagged

from .common import new_api_key, set_param


@tagged("post_install", "-at_install", "innotexia")
class TestMcpHttp(HttpCase):

    def setUp(self):
        super().setUp()
        set_param(self.env, "innotexia_mcp.enabled", "True")
        self.user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "MCP HTTP", "login": "mcp_http", "email": "mcp_http@example.com",
            "groups_id" if "groups_id" in self.env["res.users"]._fields else "group_ids": [(6, 0, [
                self.env.ref("base.group_user").id, self.env.ref("innotexia_mcp.group_mcp_user").id])],
        })
        self.key = new_api_key(self.user)

    def post(self, message, key=None, headers=None):
        hdrs = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if key:
            hdrs["Authorization"] = "Bearer %s" % key
        hdrs.update(headers or {})
        return self.url_open("/mcp", data=json.dumps(message), headers=hdrs)

    def test_full_exchange(self):
        init = self.post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                          "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "pytest-client", "version": "0.1"}}}, self.key)
        self.assertEqual(init.status_code, 200)
        self.assertEqual(init.json()["result"]["serverInfo"]["name"], "innotexia-odoo-mcp")
        notif = self.post({"jsonrpc": "2.0", "method": "notifications/initialized"}, self.key)
        self.assertEqual(notif.status_code, 202)
        call = self.post({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                          "params": {"name": "count_records", "arguments": {"model": "res.partner"}}},
                         self.key, {"MCP-Protocol-Version": "2025-06-18"})
        result = call.json()["result"]
        self.assertFalse(result["isError"])
        self.assertGreater(result["structuredContent"]["count"], 0)
        log = self.env["innotexia.mcp.log"].search([("user_id", "=", self.user.id)], limit=1)
        self.assertEqual(log.tool, "count_records")

    def test_key_scopes(self):
        ping = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        self.assertEqual(self.post(ping, new_api_key(self.user, scope="innotexia_mcp")).status_code, 200)
        self.assertEqual(self.post(ping, new_api_key(self.user, scope="odoo.plugin.outlook")).status_code, 401)

    def test_refusals(self):
        message = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
        no_key = self.post(message)
        self.assertEqual(no_key.status_code, 401)
        self.assertIn("Bearer", no_key.headers.get("WWW-Authenticate", ""))
        self.assertEqual(self.post(message, "0123456789abcdef").status_code, 401)
        self.assertEqual(self.post(message, self.key, {"Origin": "https://evil.example.com"}).status_code, 403)
        self.assertEqual(self.post(message, self.key, {"MCP-Protocol-Version": "1999-01-01"}).status_code, 400)
        self.assertEqual(self.url_open("/mcp").status_code, 405)
        self.assertEqual(self.post([message], self.key).status_code, 400)
        self.assertEqual(self.post(message, self.key).json()["result"], {})

        self.user.write({"groups_id" if "groups_id" in self.user._fields else "group_ids":
                         [(3, self.env.ref("innotexia_mcp.group_mcp_user").id)]})
        self.assertEqual(self.post(message, self.key).status_code, 403)

        set_param(self.env, "innotexia_mcp.enabled", "False")
        self.assertEqual(self.post(message, self.key).status_code, 503)
