from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..models.ai_adapters import AIProviderError

DEMO_GENERATE = "odoo.addons.innotexia_ai_fields.models.ai_adapters.DemoAdapter.generate"


@tagged("post_install", "-at_install", "innotexia")
class TestGenerate(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["innotexia.ai.provider"].search([]).write({"active": False})
        cls.provider = cls.env["innotexia.ai.provider"].create({
            "name": "Demo", "provider_type": "demo", "is_default": True,
        })
        cls.template = cls.env["innotexia.ai.template"].create({
            "name": "Profile", "model_id": cls.env.ref("base.model_res_partner").id,
            "field_id": cls.env.ref("base.field_res_partner__comment").id,
            "prompt": "Profile of {{name}}",
        })
        cls.partner = cls.env["res.partner"].create({"name": "ACME"})
        cls.ai_user = new_test_user(cls.env, login="ai_user", groups="base.group_user,innotexia_ai_fields.group_ai_user")
        cls.ai_user2 = new_test_user(cls.env, login="ai_user2", groups="base.group_user,innotexia_ai_fields.group_ai_user")
        cls.plain_user = new_test_user(cls.env, login="plain_user", groups="base.group_user")

    def _generate(self, user=None, template=None, record=None, extra=""):
        template = (template or self.template).with_user(user or self.ai_user)
        return template.innotexia_generate((record or self.partner).id, extra)

    def test_success_is_logged(self):
        result = self._generate(extra="short")
        self.assertTrue(result["ok"])
        self.assertIn("<p>", result["value"])
        log = self.env["innotexia.ai.log"].browse(result["log_id"])
        self.assertEqual(log.user_id, self.ai_user)
        self.assertEqual(log.state, "success")
        self.assertEqual((log.res_model, log.res_id), ("res.partner", self.partner.id))
        self.assertIn("Profile of ACME", log.prompt)
        self.assertIn("short", log.prompt)

    def test_provider_error_is_logged_not_raised(self):
        with patch(DEMO_GENERATE, side_effect=AIProviderError("quota exceeded")):
            result = self._generate()
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], "quota exceeded")
        log = self.env["innotexia.ai.log"].browse(result["log_id"])
        self.assertEqual((log.state, log.error_message), ("error", "quota exceeded"))

    def test_no_content_setting(self):
        self.env["ir.config_parameter"].sudo().set_param("innotexia_ai_fields.log_no_content", "True")
        log = self.env["innotexia.ai.log"].browse(self._generate()["log_id"])
        self.assertFalse(log.prompt)
        self.assertFalse(log.response)

    def test_rights(self):
        with self.assertRaises(AccessError):
            self._generate(user=self.plain_user)
        self.template.group_ids = self.env.ref("base.group_system")
        with self.assertRaises(AccessError):
            self._generate()
        visible = self.template.with_user(self.ai_user).innotexia_templates_for_user()
        self.assertNotIn(self.template.id, [t["id"] for t in visible])

    def test_record_rights_are_checked(self):
        secret = self.env["innotexia.ai.template"].create({
            "name": "Secret", "model_id": self.env.ref("base.model_ir_config_parameter").id,
            "field_id": self.env.ref("base.field_ir_config_parameter__value").id,
            "prompt": "{{key}}",
        })
        param = self.env["ir.config_parameter"].sudo().search([], limit=1)
        with self.assertRaises(AccessError):
            self._generate(template=secret, record=param)

    def test_quota(self):
        self.env["ir.config_parameter"].sudo().set_param("innotexia_ai_fields.daily_quota", "2")
        self.assertTrue(self._generate()["ok"])
        self.assertTrue(self._generate()["ok"])
        with self.assertRaises(UserError):
            self._generate()
        self.assertTrue(self._generate(user=self.ai_user2)["ok"])  # per user

    def test_users_only_see_own_logs_and_no_api_keys(self):
        self._generate()
        self._generate(user=self.ai_user2)
        own = self.env["innotexia.ai.log"].with_user(self.ai_user).search([])
        self.assertEqual(own.user_id, self.ai_user)
        with self.assertRaises(AccessError):
            self.provider.with_user(self.ai_user).read(["api_key"])
        data = self.template.with_user(self.ai_user).innotexia_templates_for_user()
        self.assertEqual(data[0]["provider_label"], "Demo")
        self.assertNotIn("api_key", str(data))

    def test_default_provider_unique(self):
        other = self.env["innotexia.ai.provider"].create({
            "name": "Other", "provider_type": "demo", "is_default": True,
        })
        self.assertFalse(self.provider.is_default)
        self.assertEqual(self.env["innotexia.ai.provider"]._get_default_provider(), other)

    def test_no_provider(self):
        self.env["innotexia.ai.provider"].search([]).write({"active": False})
        result = self._generate()
        self.assertFalse(result["ok"])
        self.assertIn("No AI provider", result["error"])

    def test_test_connection(self):
        action = self.provider.action_test_connection()
        self.assertEqual(action["params"]["type"], "success")

    def test_purge(self):
        log = self.env["innotexia.ai.log"].browse(self._generate()["log_id"])
        self.env.cr.execute("UPDATE innotexia_ai_log SET create_date = %s WHERE id = %s",
                            (fields.Datetime.now() - timedelta(days=200), log.id))
        self.env["innotexia.ai.log"].invalidate_model()
        self.env["innotexia.ai.log"]._cron_purge()
        self.assertFalse(log.exists())
