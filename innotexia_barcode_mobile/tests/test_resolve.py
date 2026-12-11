from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import BarcodeMobileCase


@tagged("post_install", "-at_install", "innotexia")
class TestResolve(BarcodeMobileCase):
    def test_codes(self):
        api = self.env["innotexia.barcode.mobile"]
        self.assertEqual(api._resolve("IBM0001")["product"], self.p_plain)
        box = api._resolve("IBM-BOX-6")
        self.assertEqual((box["product"], box["qty"]), (self.p_plain, 6))
        self.assertEqual(api._resolve("IBM-PLAIN")["product"], self.p_plain)
        lot = api._resolve("IBM-LOT-A")
        self.assertEqual((lot["type"], lot["product"]), ("lot", self.p_lot))
        self.assertEqual(api._resolve("IBM-LOC-SHELF")["location"], self.shelf)
        picking = self._picking("in", [(self.p_plain, 1)])
        self.assertEqual(api._resolve(picking.name)["picking"], picking)
        self.assertEqual(api._resolve("NOPE-404")["type"], "unknown")
        self.assertEqual(api._resolve("  ")["type"], "unknown")

    def test_lookup(self):
        self._add_stock(self.p_plain, 7)
        res = self.api.lookup("IBM0001")["product"]
        self.assertEqual(res["qty_available"], 7)
        self.assertEqual(len(res["quants"]), 1)
        loc = self.api.lookup("IBM-LOC-STOCK")["location"]
        self.assertIn(self.p_plain.display_name, [q["product"] for q in loc["quants"]])
        with self.assertRaises(UserError):
            self.api.lookup("NOPE-404")
