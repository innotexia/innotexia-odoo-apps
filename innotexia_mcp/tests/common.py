import inspect
from datetime import timedelta

from odoo import fields
from odoo.tests import TransactionCase


def set_param(env, key, value):
    icp = env["ir.config_parameter"].sudo()
    setter = getattr(icp, "set_str", None)
    (setter or icp.set_param)(key, value)


def new_api_key(user, scope="rpc"):
    """Generate an API key for ``user`` on Odoo 17 (scope, name) and 18+ (…, expiration_date)."""
    keys = user.env["res.users.apikeys"].with_user(user).sudo(False)
    params = inspect.signature(keys._generate).parameters
    if "expiration_date" in params:
        return keys._generate(scope, "MCP test", fields.Datetime.now() + timedelta(days=1))
    return keys._generate(None, "MCP test")


class McpCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        set_param(cls.env, "innotexia_mcp.enabled", "True")
        set_param(cls.env, "innotexia_mcp.allow_delete", "False")
        cls.env["innotexia.mcp.model"].search([]).unlink()  # demo data opens res.partner
        cls.group_user = cls.env.ref("innotexia_mcp.group_mcp_user")
        cls.mcp_user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "MCP Tester", "login": "mcp_tester", "email": "mcp@example.com",
            "groups_id" if "groups_id" in cls.env["res.users"]._fields else "group_ids":
                [(6, 0, [cls.env.ref("base.group_user").id, cls.env.ref("base.group_partner_manager").id,
                         cls.group_user.id])],
        })
        cls.partner_a = cls.env["res.partner"].create({"name": "Visible Alpha", "city": "Nouakchott", "is_company": True})
        cls.partner_b = cls.env["res.partner"].create({"name": "Visible Beta", "city": "Nouadhibou", "is_company": True})

    def server(self, user=None):
        return self.env["innotexia.mcp.server"].with_user(user or self.mcp_user).with_context(mcp_client="test-client")

    def rpc(self, method, params=None, user=None, mid=1):
        message = {"jsonrpc": "2.0", "id": mid, "method": method}
        if params is not None:
            message["params"] = params
        return self.server(user)._mcp_handle(message, client="test-client")

    def call(self, tool, user=None, **arguments):
        response = self.rpc("tools/call", {"name": tool, "arguments": arguments}, user=user)
        self.assertIn("result", response, response)
        return response["result"]

    def ok(self, tool, user=None, **arguments):
        result = self.call(tool, user=user, **arguments)
        self.assertFalse(result["isError"], result["content"][0]["text"])
        return result["structuredContent"]

    def ko(self, tool, user=None, **arguments):
        result = self.call(tool, user=user, **arguments)
        self.assertTrue(result["isError"], result)
        return result["content"][0]["text"]
