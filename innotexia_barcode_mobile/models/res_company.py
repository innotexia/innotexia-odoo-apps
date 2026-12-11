from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    barcode_mobile_allow_extra = fields.Boolean(
        string="Mobile Barcode: allow unexpected products",
        default=True,
        help="When a scanned product is not planned in a transfer, add it to the transfer "
        "instead of refusing the scan.",
    )
