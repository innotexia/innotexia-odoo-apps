from odoo.tests import TransactionCase, new_test_user


class BarcodeMobileCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.user = new_test_user(
            cls.env, login="ibm_stock_user", groups="stock.group_stock_user,stock.group_production_lot",
            name="Stock Scanner",
        )
        cls.manager = new_test_user(
            cls.env, login="ibm_stock_manager", groups="stock.group_stock_manager,stock.group_production_lot",
            name="Stock Manager",
        )
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.stock = cls.warehouse.lot_stock_id
        cls.stock.barcode = "IBM-LOC-STOCK"
        cls.shelf = cls.env["stock.location"].create({
            "name": "IBM Shelf", "location_id": cls.stock.id, "barcode": "IBM-LOC-SHELF"})
        cls.supplier = cls.env.ref("stock.stock_location_suppliers")
        cls.customer = cls.env.ref("stock.stock_location_customers")
        cls.partner = cls.env["res.partner"].create({"name": "IBM Vendor"})
        Product = cls.env["product.product"]
        cls.p_plain = Product.create({
            "name": "IBM Plain", "detailed_type": "product", "barcode": "IBM0001", "default_code": "IBM-PLAIN"})
        cls.p_other = Product.create({"name": "IBM Other", "detailed_type": "product", "barcode": "IBM0002"})
        cls.p_lot = Product.create({
            "name": "IBM Lot", "detailed_type": "product", "barcode": "IBM0003", "tracking": "lot"})
        cls.p_serial = Product.create({
            "name": "IBM Serial", "detailed_type": "product", "barcode": "IBM0004", "tracking": "serial"})
        cls.packaging = cls.env["innotexia.barcode.mobile"]._create_packaging(cls.p_plain, "IBM box", 6, "IBM-BOX-6")
        cls.lot_a = cls.env["stock.lot"].create({
            "name": "IBM-LOT-A", "product_id": cls.p_lot.id, "company_id": cls.env.company.id})
        cls.api = cls.env["innotexia.barcode.mobile"].with_user(cls.user)
        # In 17.0 only stock managers may apply an inventory adjustment (Odoo rule).
        cls.api_manager = cls.env["innotexia.barcode.mobile"].with_user(cls.manager)

    @classmethod
    def _picking(cls, kind, lines, assign=True):
        ptype = {"in": cls.warehouse.in_type_id, "out": cls.warehouse.out_type_id}[kind]
        src, dest = (cls.supplier, cls.stock) if kind == "in" else (cls.stock, cls.customer)
        picking = cls.env["stock.picking"].create({
            "picking_type_id": ptype.id,
            "partner_id": cls.partner.id,
            "location_id": src.id,
            "location_dest_id": dest.id,
            "move_ids": [(0, 0, cls.env["innotexia.barcode.mobile"]._move_vals(product, {
                "product_id": product.id,
                "product_uom": product.uom_id.id,
                "product_uom_qty": qty,
                "location_id": src.id,
                "location_dest_id": dest.id,
            })) for product, qty in lines],
        })
        picking.action_confirm()
        if assign:
            picking.action_assign()
        return picking

    def _add_stock(self, product, qty, lot=False, location=None):
        self.env["stock.quant"]._update_available_quantity(product, location or self.stock, qty, lot_id=lot)
