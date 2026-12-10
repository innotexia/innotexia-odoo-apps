from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import BarcodeMobileCase


@tagged("post_install", "-at_install", "innotexia")
class TestPicking(BarcodeMobileCase):
    def _line(self, data, product):
        return next(l for l in data["lines"] if l["product"]["id"] == product.id)

    def test_receipt_full(self):
        picking = self._picking("in", [(self.p_plain, 7), (self.p_other, 1)])
        data = self.api.scan_picking(picking.id, "IBM0001")
        self.assertEqual(data["message"]["level"], "success")
        data = self.api.scan_picking(picking.id, "IBM-BOX-6")  # packaging of 6
        self.assertEqual(self._line(data, self.p_plain)["scanned"], 7)
        self.assertTrue(self._line(data, self.p_plain)["complete"])
        self.api.scan_picking(picking.id, "IBM0002")
        res = self.api.validate_picking(picking.id, True)
        self.assertTrue(res["done"])
        self.assertEqual(picking.state, "done")
        self.assertEqual(self.p_plain.qty_available, 7)
        self.assertFalse(picking.barcode_scan_ids)

    def test_more_than_planned_warns(self):
        picking = self._picking("in", [(self.p_plain, 1)])
        self.api.scan_picking(picking.id, "IBM0001")
        data = self.api.scan_picking(picking.id, "IBM0001")
        self.assertEqual(data["message"]["level"], "warning")

    def test_partial_with_and_without_backorder(self):
        picking = self._picking("in", [(self.p_plain, 5)])
        self.api.set_move_qty(picking.id, picking.move_ids.id, 2)
        res = self.api.validate_picking(picking.id, True)
        self.assertTrue(res["done"])
        self.assertEqual(len(res["backorders"]), 1)
        backorder = picking.backorder_ids
        self.assertEqual(backorder.move_ids.product_uom_qty, 3)

        picking2 = self._picking("in", [(self.p_other, 5)])
        self.api.scan_picking(picking2.id, "IBM0002")
        res = self.api.validate_picking(picking2.id, False)
        self.assertTrue(res["done"])
        self.assertFalse(res["backorders"])
        self.assertEqual(self.p_other.qty_available, 1)

    def test_lot_receipt_new_lot(self):
        picking = self._picking("in", [(self.p_lot, 3)])
        data = self.api.scan_picking(picking.id, "IBM0003")
        self.assertEqual(data["need_lot"]["id"], self.p_lot.id)
        self.api.scan_picking(picking.id, "NEW-LOT-1", self.p_lot.id)
        self.api.scan_picking(picking.id, "NEW-LOT-1", self.p_lot.id)
        data = self.api.scan_picking(picking.id, "IBM-LOT-A")  # existing lot, alone
        line = self._line(data, self.p_lot)
        self.assertEqual(line["scanned"], 3)
        self.assertEqual(sorted(s["lot"] for s in line["scans"]), ["IBM-LOT-A", "NEW-LOT-1"])
        self.assertTrue(self.api.validate_picking(picking.id, True)["done"])
        new_lot = self.env["stock.lot"].search([("name", "=", "NEW-LOT-1")])
        self.assertEqual(new_lot.product_qty, 2)
        self.assertEqual(self.lot_a.product_qty, 1)

    def test_serial_receipt(self):
        picking = self._picking("in", [(self.p_serial, 2)])
        data = self.api.scan_picking(picking.id, "SN-1", self.p_serial.id)
        self.assertEqual(data["need_lot"]["id"], self.p_serial.id)  # waits for the next serial
        with self.assertRaises(UserError):
            self.api.scan_picking(picking.id, "SN-1", self.p_serial.id)
        data = self.api.scan_picking(picking.id, "SN-2", self.p_serial.id)
        self.assertFalse(data["need_lot"])  # line complete
        self.assertTrue(self.api.validate_picking(picking.id, True)["done"])
        self.assertEqual(self.p_serial.qty_available, 2)
        self.assertEqual(len(picking.move_line_ids), 2)

    def test_delivery_with_lots(self):
        lot_b = self.env["stock.lot"].create({
            "name": "IBM-LOT-B", "product_id": self.p_lot.id, "company_id": self.env.company.id})
        self._add_stock(self.p_lot, 5, lot=self.lot_a)
        self._add_stock(self.p_lot, 5, lot=lot_b)
        self._add_stock(self.p_plain, 10)
        picking = self._picking("out", [(self.p_lot, 4), (self.p_plain, 2)])
        self.api.scan_picking(picking.id, "IBM-LOT-B")
        self.api.scan_picking(picking.id, "IBM-LOT-B")
        self.api.scan_picking(picking.id, "IBM-LOT-A")
        self.api.scan_picking(picking.id, "IBM-LOT-A")
        self.api.fill_picking(picking.id)
        with self.assertRaises(UserError):  # unknown lot on a delivery
            self.api.scan_picking(picking.id, "NO-SUCH-LOT", self.p_lot.id)
        self.assertTrue(self.api.validate_picking(picking.id, True)["done"])
        self.assertEqual(lot_b.product_qty, 3)
        self.assertEqual(self.lot_a.product_qty, 3)
        self.assertEqual(self.p_plain.qty_available, 8)

    def test_unexpected_product(self):
        picking = self._picking("in", [(self.p_plain, 1)])
        data = self.api.scan_picking(picking.id, "IBM0002")
        self.assertEqual(self._line(data, self.p_other)["scanned"], 1)
        self.env.company.barcode_mobile_allow_extra = False
        picking2 = self._picking("in", [(self.p_plain, 1)])
        with self.assertRaises(UserError):
            self.api.scan_picking(picking2.id, "IBM0002")

    def test_errors_and_reset(self):
        picking = self._picking("in", [(self.p_plain, 1)])
        with self.assertRaises(UserError):
            self.api.scan_picking(picking.id, "NOPE-404")
        with self.assertRaises(UserError):
            self.api.validate_picking(picking.id, True)  # nothing scanned
        self.api.scan_picking(picking.id, "IBM0001")
        data = self.api.reset_picking(picking.id)
        self.assertEqual(data["scanned"], 0)
        other = self._picking("in", [(self.p_other, 1)])
        res = self.api.scan_picking(picking.id, other.name)
        self.assertEqual(res["open_picking"], other.id)
        info = self.api.scan_picking(picking.id, "IBM-LOC-SHELF")
        self.assertEqual(info["message"]["level"], "info")

    def test_remove_lot_line(self):
        picking = self._picking("in", [(self.p_lot, 2)])
        data = self.api.scan_picking(picking.id, "IBM-LOT-A")
        scan_id = self._line(data, self.p_lot)["scans"][0]["id"]
        data = self.api.set_scan_qty(picking.id, scan_id, 0)
        self.assertEqual(self._line(data, self.p_lot)["scanned"], 0)
        with self.assertRaises(UserError):
            self.api.set_move_qty(picking.id, picking.move_ids.id, 2)  # tracked: lots required
