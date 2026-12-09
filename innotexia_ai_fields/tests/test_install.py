from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestInstall(TransactionCase):
    def test_groups(self):
        user = self.env.ref("innotexia_ai_fields.group_ai_user")
        manager = self.env.ref("innotexia_ai_fields.group_ai_manager")
        self.assertIn(user, manager.implied_ids)
        self.assertTrue(self.env.ref("base.user_admin").has_group("innotexia_ai_fields.group_ai_manager"))

    def test_settings(self):
        settings = self.env["res.config.settings"].create({
            "inx_ai_daily_quota": 5, "inx_ai_log_retention_days": 30, "inx_ai_log_no_content": True,
        })
        settings.execute()
        icp = self.env["ir.config_parameter"].sudo()
        self.assertEqual(icp.get_param("innotexia_ai_fields.daily_quota"), "5")
        self.assertEqual(icp.get_param("innotexia_ai_fields.log_retention_days"), "30")
        self.assertTrue(icp.get_param("innotexia_ai_fields.log_no_content"))
