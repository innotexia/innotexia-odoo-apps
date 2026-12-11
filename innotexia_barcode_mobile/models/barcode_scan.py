from odoo import api, fields, models


class BarcodeScan(models.Model):
    """Quantities scanned on the phone for one transfer, before validation.

    Kept apart from the stock moves so that a scan session can be resumed,
    corrected or abandoned without touching reservations.
    """

    _name = "innotexia.barcode.scan"
    _description = "Mobile Barcode Scan Line"
    _order = "id"

    picking_id = fields.Many2one("stock.picking", required=True, ondelete="cascade", index=True)
    move_id = fields.Many2one("stock.move", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="picking_id.company_id", store=True)
    product_id = fields.Many2one(related="move_id.product_id", store=True)
    lot_id = fields.Many2one("stock.lot", string="Lot/Serial Number", ondelete="cascade")
    lot_name = fields.Char(string="New Lot/Serial Number")
    quantity = fields.Float(digits="Product Unit of Measure", default=0.0)
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, readonly=True)

    @api.depends("lot_id", "lot_name")
    def _compute_display_name(self):
        for scan in self:
            scan.display_name = scan.lot_id.name or scan.lot_name or scan.product_id.display_name
