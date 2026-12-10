from odoo.tests import tagged

from .common import BarcodeMobileCase


@tagged("post_install", "-at_install", "innotexia")
class TestInstall(BarcodeMobileCase):
    def test_groups(self):
        user_group = self.env.ref("innotexia_barcode_mobile.group_barcode_mobile_user")
        manager_group = self.env.ref("innotexia_barcode_mobile.group_barcode_mobile_manager")
        self.assertIn(user_group, manager_group.implied_ids)
        self.assertIn(user_group, self.env.ref("stock.group_stock_user").implied_ids)
        self.assertTrue(self.user.has_group("innotexia_barcode_mobile.group_barcode_mobile_user"))

    def test_client_action_and_button(self):
        action = self.env.ref("innotexia_barcode_mobile.action_barcode_mobile")
        self.assertEqual(action.tag, "innotexia_barcode_mobile.main")
        picking = self._picking("in", [(self.p_plain, 2)])
        res = picking.action_open_barcode_mobile()
        self.assertEqual(res["params"]["picking_id"], picking.id)

    def test_home(self):
        self._picking("in", [(self.p_plain, 2)])
        home = self.api.get_home()
        self.assertGreaterEqual(home["counts"]["incoming"], 1)
        self.assertIn("outgoing", home["counts"])
        names = [p["name"] for p in self.api.get_pickings("incoming", "")]
        self.assertTrue(names)
