from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestInstall(TransactionCase):
    def test_groups_exist(self):
        user_group = self.env.ref("innotexia_mcp.group_mcp_user")
        manager_group = self.env.ref("innotexia_mcp.group_mcp_manager")
        self.assertIn(user_group, manager_group.implied_ids)
