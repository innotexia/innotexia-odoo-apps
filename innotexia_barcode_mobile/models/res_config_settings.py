from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    barcode_mobile_allow_extra = fields.Boolean(
        related="company_id.barcode_mobile_allow_extra", readonly=False
    )
