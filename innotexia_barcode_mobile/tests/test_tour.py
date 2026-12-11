from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestTour(HttpCase):
    def test_mobile_screen(self):
        product = self.env["product.product"].create({
            "name": "IBM Plain", "detailed_type": "product", "barcode": "IBM0001"})
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", self.env.company.id)], limit=1)
        supplier = self.env.ref("stock.stock_location_suppliers")
        picking = self.env["stock.picking"].create({
            "picking_type_id": warehouse.in_type_id.id,
            "origin": "IBM-TOUR-1",
            "location_id": supplier.id,
            "location_dest_id": warehouse.lot_stock_id.id,
            "move_ids": [(0, 0, self.env["innotexia.barcode.mobile"]._move_vals(product, {
                "product_id": product.id, "product_uom": product.uom_id.id,
                "product_uom_qty": 1, "location_id": supplier.id,
                "location_dest_id": warehouse.lot_stock_id.id,
            }))],
        })
        picking.action_confirm()
        self.start_tour("/web#action=innotexia_barcode_mobile.action_barcode_mobile",
                        "innotexia_barcode_mobile_tour", login="admin")
        self.assertEqual(picking.state, "done")
        self.assertEqual(product.qty_available, 1)
