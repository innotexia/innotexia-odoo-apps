from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import BarcodeMobileCase


@tagged("post_install", "-at_install", "innotexia")
class TestInventory(BarcodeMobileCase):
    def test_count_and_apply(self):
        self._add_stock(self.p_plain, 10)
        inv = self.api.get_inventory(False)
        self.assertEqual(inv["location"]["id"], self.stock.id)
        inv = self.api.scan_inventory(self.stock.id, "IBM0001")
        inv = self.api.scan_inventory(self.stock.id, "IBM-BOX-6")
        line = inv["lines"][0]
        self.assertEqual(line["counted"], 7)
        self.assertEqual(line["diff"], -3)
        inv = self.api.set_count(self.stock.id, line["quant_id"], 8)
        self.assertEqual(inv["lines"][0]["counted"], 8)
        with self.assertRaises(UserError):  # counted by a user, applied by a manager
            self.api.apply_inventory(self.stock.id)
        inv = self.api_manager.apply_inventory(self.stock.id)
        self.assertEqual(inv["message"]["level"], "success")
        self.assertFalse(inv["lines"])
        self.assertEqual(self.p_plain.with_context(location=self.stock.id).qty_available, 8)

    def test_switch_location_and_lots(self):
        inv = self.api.scan_inventory(self.stock.id, "IBM-LOC-SHELF")
        self.assertEqual(inv["location"]["id"], self.shelf.id)
        inv = self.api.scan_inventory(self.shelf.id, "IBM0003")
        self.assertEqual(inv["need_lot"]["id"], self.p_lot.id)
        inv = self.api.scan_inventory(self.shelf.id, "SHELF-LOT-9", self.p_lot.id)
        self.assertEqual(inv["lines"][0]["lot"], "SHELF-LOT-9")
        inv = self.api.scan_inventory(self.shelf.id, "IBM0004")
        inv = self.api.scan_inventory(self.shelf.id, "SN-SHELF-1", self.p_serial.id)
        with self.assertRaises(UserError):
            self.api.scan_inventory(self.shelf.id, "SN-SHELF-1")
        self.api_manager.apply_inventory(self.shelf.id)
        lot = self.env["stock.lot"].search([("name", "=", "SHELF-LOT-9")])
        self.assertEqual(lot.product_qty, 1)
        self.assertEqual(self.p_serial.qty_available, 1)

    def test_remove_and_errors(self):
        inv = self.api.scan_inventory(self.stock.id, "IBM0002")
        inv = self.api.set_count(self.stock.id, inv["lines"][0]["quant_id"], -1)
        self.assertFalse(inv["lines"])
        with self.assertRaises(UserError):
            self.api.apply_inventory(self.stock.id)
        with self.assertRaises(UserError):
            self.api.scan_inventory(self.stock.id, "NOPE-404")
        service = self.env["product.product"].create({"name": "IBM Service", "type": "service", "barcode": "IBM-SRV"})
        self.assertTrue(service)
        with self.assertRaises(UserError):
            self.api.scan_inventory(self.stock.id, "IBM-SRV")
        with self.assertRaises(UserError):
            self.api.get_inventory(self.customer.id)
