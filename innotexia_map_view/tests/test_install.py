from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestInstall(TransactionCase):
    def test_groups_exist(self):
        user_group = self.env.ref("innotexia_map_view.group_map_view_user")
        manager_group = self.env.ref("innotexia_map_view.group_map_view_manager")
        self.assertIn(user_group, manager_group.implied_ids)

    def test_contacts_action_has_map(self):
        action = self.env.ref("contacts.action_contacts")
        self.assertIn("osm_map", action.view_mode.split(","))

    def test_cron_inactive_by_default(self):
        cron = self.env.ref("innotexia_map_view.ir_cron_inx_geocode")
        self.assertFalse(cron.active)

    def test_settings_toggle_cron(self):
        settings = self.env["res.config.settings"].create({"inx_map_auto_geocode": True})
        settings.execute()
        self.assertTrue(self.env.ref("innotexia_map_view.ir_cron_inx_geocode").active)
        settings = self.env["res.config.settings"].create({"inx_map_auto_geocode": False})
        settings.execute()
        self.assertFalse(self.env.ref("innotexia_map_view.ir_cron_inx_geocode").active)
