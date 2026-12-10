from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged

from .common import BarcodeMobileCase


@tagged("post_install", "-at_install", "innotexia")
class TestSecurity(BarcodeMobileCase):
    def test_non_stock_user_refused(self):
        basic = new_test_user(self.env, login="ibm_basic", groups="base.group_user")
        api = self.env["innotexia.barcode.mobile"].with_user(basic)
        for call in (lambda: api.get_home(), lambda: api.lookup("IBM0001"),
                     lambda: api.get_inventory(False)):
            with self.assertRaises(AccessError):
                call()

    def test_other_company_scans_hidden(self):
        picking = self._picking("in", [(self.p_plain, 1)])
        self.api.scan_picking(picking.id, "IBM0001")
        other = self.env["res.company"].create({"name": "IBM Other Co"})
        outsider = new_test_user(self.env, login="ibm_outsider", groups="stock.group_stock_user",
                                 company_id=other.id, company_ids=[(6, 0, other.ids)])
        scans = self.env["innotexia.barcode.scan"].with_user(outsider).search([])
        self.assertFalse(scans)
