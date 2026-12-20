from odoo import models
from odoo.tools import get_lang

from .arabic_words import amount_in_words


class ResCurrency(models.Model):
    _inherit = "res.currency"

    def amount_to_text(self, amount):
        """Correct Arabic amounts in words (currency forms, khoums for the ouguiya...)."""
        self.ensure_one()
        lang = get_lang(self.env)
        if (lang.iso_code or lang.code or "").split("_")[0] == "ar":
            label = self.currency_unit_label or self.name
            return amount_in_words(amount, self.name, self.decimal_places, unit_forms=(label,) * 4 + (False,))
        return super().amount_to_text(amount)
