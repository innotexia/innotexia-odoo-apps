from odoo import api, models


class BarcodeMobileDemo(models.AbstractModel):
    """Demo records created by code (no XML id), so uninstalling the module never
    tries to delete products or lots that stock moves still reference."""

    _inherit = "innotexia.barcode.mobile"

    @api.model
    def _load_demo_data(self):
        Product = self.env["product.product"]
        if Product.search_count([("barcode", "=", "6291041500213")]):
            return
        unit = self.env.ref("uom.product_uom_unit")
        warehouse = self._default_warehouse()
        stock = warehouse.lot_stock_id
        if not stock.barcode:
            stock.barcode = "WH-STOCK"

        def product(name, code, barcode, price, tracking="none"):
            return Product.create({
                "name": name, "is_storable": True, "default_code": code, "barcode": barcode,
                "list_price": price, "standard_price": round(price / 2, 2), "tracking": tracking,
            })

        cable = product("USB-C Cable 1 m", "CAB-USBC-1", "6291041500213", 4.5)
        charger = product("Wall Charger 20 W", "CHG-20W", "6291041500220", 12.0)
        milk = product("Powdered Milk 400 g", "MLK-400", "6291041500237", 3.2, "lot")
        phone = product("Smartphone X2", "PHN-X2", "6291041500244", 189.0, "serial")
        self.env["product.packaging"].create({
            "name": "Box of 10", "product_id": cable.id, "qty": 10, "barcode": "16291041500210"})
        lot = self.env["stock.lot"].create({
            "name": "MLK-2612-A", "product_id": milk.id, "company_id": self.env.company.id})

        Quant = self.env["stock.quant"].with_context(inventory_mode=True)
        quants = Quant.create({"product_id": milk.id, "location_id": stock.id, "lot_id": lot.id,
                               "inventory_quantity": 40})
        quants |= Quant.create({"product_id": charger.id, "location_id": stock.id, "inventory_quantity": 25})
        quants |= Quant.create({"product_id": cable.id, "location_id": stock.id, "inventory_quantity": 60})
        quants.action_apply_inventory()

        def picking(ptype, partner_xmlid, origin, src, dest, lines):
            partner = self.env.ref(partner_xmlid, raise_if_not_found=False)
            pick = self.env["stock.picking"].create({
                "picking_type_id": ptype.id,
                "partner_id": partner.id if partner else False,
                "origin": origin,
                "location_id": src.id,
                "location_dest_id": dest.id,
                "move_ids": [(0, 0, {
                    "name": prod.name, "product_id": prod.id, "product_uom": unit.id,
                    "product_uom_qty": qty, "location_id": src.id, "location_dest_id": dest.id,
                }) for prod, qty in lines],
            })
            pick.action_confirm()
            pick.action_assign()
            return pick

        picking(warehouse.in_type_id, "base.res_partner_1", "PO-DEMO-0042",
                self.env.ref("stock.stock_location_suppliers"), stock,
                [(cable, 20), (charger, 12), (phone, 3)])
        picking(warehouse.out_type_id, "base.res_partner_2", "SO-DEMO-0108",
                stock, self.env.ref("stock.stock_location_customers"),
                [(milk, 6), (charger, 4)])
