from odoo import _, fields, models


class StockPicking(models.Model):
    _inherit = "stock.picking"

    barcode_scan_ids = fields.One2many("innotexia.barcode.scan", "picking_id", string="Mobile Scans")

    def action_open_barcode_mobile(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "innotexia_barcode_mobile.main",
            "name": _("Mobile Barcode"),
            "params": {"picking_id": self.id},
            "target": "fullscreen",
        }
