from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import McpCase, set_param


@tagged("post_install", "-at_install", "innotexia")
class TestMcpProtocol(McpCase):

    def test_initialize(self):
        result = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                         "clientInfo": {"name": "test", "version": "1"}})["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertIn("tools", result["capabilities"])
        self.assertIn("MCP Tester", result["instructions"])
        unknown = self.rpc("initialize", {"protocolVersion": "1999-01-01"})["result"]
        self.assertEqual(unknown["protocolVersion"], "2025-11-25")

    def test_json_rpc_errors(self):
        self.assertIsNone(self.server()._mcp_handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.assertEqual(self.rpc("nope")["error"]["code"], -32601)
        self.assertEqual(self.server()._mcp_handle({"id": 3})["error"]["code"], -32600)
        self.assertEqual(self.rpc("ping")["result"], {})
        self.assertEqual(self.rpc("tools/call", {"name": "drop_database"})["error"]["code"], -32602)

    def test_read_only_by_default(self):
        names = [t["name"] for t in self.rpc("tools/list")["result"]["tools"]]
        self.assertEqual(names, ["list_models", "describe_model", "search_records", "read_records",
                                 "count_records", "aggregate"])
        self.env["innotexia.mcp.model"].create({"model_id": self.env.ref("base.model_res_partner").id,
                                                "can_write": True, "can_delete": True})
        names = [t["name"] for t in self.rpc("tools/list")["result"]["tools"]]
        self.assertIn("update_record", names)
        self.assertNotIn("create_record", names)
        self.assertNotIn("delete_record", names, "deletion also needs the global setting")
        set_param(self.env, "innotexia_mcp.allow_delete", "True")
        names = [t["name"] for t in self.rpc("tools/list")["result"]["tools"]]
        self.assertIn("delete_record", names)

    def test_resources_and_prompts(self):
        self.assertEqual(self.rpc("resources/list")["result"]["resources"][0]["uri"], "odoo://context")
        text = self.rpc("resources/read", {"uri": "odoo://context"})["result"]["contents"][0]["text"]
        self.assertIn("MCP Tester", text)
        self.assertEqual(self.rpc("resources/read", {"uri": "odoo://other"})["error"]["code"], -32002)
        prompts = [p["name"] for p in self.rpc("prompts/list")["result"]["prompts"]]
        self.assertIn("overdue_invoices", prompts)
        self.assertEqual(self.rpc("prompts/get", {"name": "sales_summary"})["result"]["messages"][0]["role"], "user")


@tagged("post_install", "-at_install", "innotexia")
class TestMcpTools(McpCase):

    def test_list_and_describe(self):
        models = {m["model"] for m in self.ok("list_models")["models"]}
        self.assertIn("res.partner", models)
        for hidden in ("ir.config_parameter", "res.users.apikeys", "innotexia.mcp.log", "innotexia.mcp.model"):
            self.assertNotIn(hidden, models)
        self.assertIn("res.partner", {m["model"] for m in self.ok("list_models", search="partner")["models"]})
        fields = self.ok("describe_model", model="res.partner")["fields"]
        self.assertIn("name", fields)
        self.assertFalse([f for f in fields if "signup" in f or "password" in f])
        self.assertIn("not available", self.ko("describe_model", model="ir.config_parameter"))
        self.assertIn("not available", self.ko("describe_model", model="res.users.apikeys"))

    def test_search_read_count(self):
        found = self.ok("search_records", model="res.partner", domain=[["name", "like", "Visible"]],
                        fields=["name", "city"], order="name desc")
        self.assertEqual(found["total"], 2)
        self.assertEqual([r["name"] for r in found["records"]], ["Visible Beta", "Visible Alpha"])
        default = self.ok("search_records", model="res.partner", domain=[["id", "=", self.partner_a.id]])
        self.assertIn("display_name", default["records"][0])
        read = self.ok("read_records", model="res.partner", ids=[self.partner_a.id, 999999999], fields=["name"])
        self.assertEqual(read["records"][0]["name"], "Visible Alpha")
        self.assertEqual(read["missing_ids"], [999999999])
        self.assertEqual(self.ok("count_records", model="res.partner", domain=[["name", "like", "Visible"]])["count"], 2)
        self.assertIn("Unknown", self.ko("search_records", model="res.partner", fields=["no_such_field"]))
        self.assertIn("cannot be used", self.ko("search_records", model="res.partner",
                                                domain=[["signup_token", "!=", False]]))
        self.assertIn("order", self.ko("search_records", model="res.partner", order="name; drop table"))

    def test_aggregate(self):
        groups = self.ok("aggregate", model="res.partner", domain=[["name", "like", "Visible"]],
                         group_by=["city"], measures=["id:count"])["groups"]
        self.assertEqual({g["city"]: g["count"] for g in groups}, {"Nouakchott": 1, "Nouadhibou": 1})
        self.env["res.partner"].create({"name": "Visible Gamma", "city": "Nouakchott"})
        groups = self.ok("aggregate", model="res.partner", domain=[["name", "like", "Visible"]], group_by=["city"])["groups"]
        self.assertEqual(groups[0], {"city": "Nouakchott", "count": 2}, "biggest group first")
        self.assertIn("Cannot group", self.ko("aggregate", model="res.partner", group_by=["nope"]))
        self.assertIn("order", self.ko("aggregate", model="res.partner", group_by=["city"], order="email"))

    def test_user_rights_apply(self):
        """A record rule on the user's group limits what the assistant sees: no sudo anywhere."""
        group = self.env["res.groups"].create({"name": "Only Alpha"})
        self.mcp_user.write({"groups_id" if "groups_id" in self.mcp_user._fields else "group_ids": [(4, group.id)]})
        self.env["ir.rule"].create({
            "name": "only alpha", "model_id": self.env.ref("base.model_res_partner").id,
            "groups": [(4, group.id)], "domain_force": "[('name', '!=', 'Visible Beta')]",
        })
        found = self.ok("search_records", model="res.partner", domain=[["name", "like", "Visible"]], fields=["name"])
        self.assertEqual([r["name"] for r in found["records"]], ["Visible Alpha"])

    def test_writing_needs_permission(self):
        self.assertIn("Unknown tool", self.rpc("tools/call", {"name": "update_record", "arguments": {}})["error"]["message"])
        self.env["innotexia.mcp.model"].create({"model_id": self.env.ref("base.model_res_partner").id,
                                                "can_write": True, "can_post": True})
        self.ok("update_record", model="res.partner", ids=[self.partner_a.id], values={"city": "Rosso"})
        self.assertEqual(self.partner_a.city, "Rosso")
        self.assertTrue(any("through MCP" in (m.body or "") for m in self.partner_a.message_ids))
        self.assertIn("not allowed", self.ko("update_record", model="res.users", ids=[self.mcp_user.id],
                                             values={"name": "x"}))
        self.assertIn("Unknown or hidden", self.ko("update_record", model="res.partner", ids=[self.partner_a.id],
                                                   values={"signup_token": "x"}))
        posted = self.ok("post_message", model="res.partner", id=self.partner_a.id, body="Call back on Monday")
        message = self.env["mail.message"].browse(posted["message_id"])
        self.assertIn("Call back on Monday", message.body)
        self.assertIn("test-client", message.body)

    def test_failed_call_changes_nothing_and_is_logged(self):
        self.env["innotexia.mcp.model"].create({"model_id": self.env.ref("base.model_res_partner").id,
                                                "can_write": True})
        Log = self.env["innotexia.mcp.log"]
        before = Log.search_count([])
        self.ko("update_record", model="res.partner", ids=[self.partner_a.id], values={"parent_id": self.partner_a.id})
        self.assertFalse(self.partner_a.parent_id)
        last = Log.search([], limit=1)
        self.assertEqual(Log.search_count([]), before + 1)
        self.assertEqual((last.tool, last.state, last.user_id), ("update_record", "error", self.mcp_user))
        self.ok("count_records", model="res.partner")
        self.assertEqual(Log.search([], limit=1).state, "done")

    def test_delete(self):
        self.env["innotexia.mcp.model"].create({"model_id": self.env.ref("base.model_res_partner").id,
                                                "can_delete": True})
        set_param(self.env, "innotexia_mcp.allow_delete", "True")
        target = self.env["res.partner"].create({"name": "To delete"})
        self.ok("delete_record", user=self.env.ref("base.user_admin"), model="res.partner", ids=[target.id])
        self.assertFalse(target.exists())

    def test_read_only_models_cannot_be_opened(self):
        with self.assertRaises(ValidationError):
            self.env["innotexia.mcp.model"].create({"model_id": self.env.ref("base.model_res_users").id,
                                                    "can_write": True})

    def test_connect_screen(self):
        screen = self.env["innotexia.mcp.connect"].with_user(self.mcp_user).create({})
        self.assertTrue(screen.url.endswith("/mcp"))
        self.assertIn("claude mcp add", screen.examples)
        screen.action_test()
        self.assertIn("OK", screen.test_result)

    def test_log_purge(self):
        log = self.env["innotexia.mcp.log"].create({"tool": "count_records", "state": "done"})
        self.env.cr.execute("UPDATE innotexia_mcp_log SET create_date = now() - interval '200 days' WHERE id = %s",
                            [log.id])
        self.env["innotexia.mcp.log"]._cron_purge()
        self.assertFalse(log.exists())
