from urllib.parse import quote

from odoo import models

from .ir_qweb import second_lang


class AccountMove(models.Model):
    _inherit = "account.move"

    def _iar_second_lang(self):
        return second_lang(self.env.context.get("iar_bilingual"), self.env.lang or "en_US")

    def _iar_amount_words_second(self):
        """Total in words in the second language (bilingual rendering only)."""
        self.ensure_one()
        lang2 = self._iar_second_lang()
        if not lang2 or not self.currency_id:
            return ""
        return self.currency_id.with_context(lang=lang2).amount_to_text(self.amount_total)

    def _iar_qr_src(self):
        """Image URL of a QR code that opens the invoice in the customer portal."""
        self.ensure_one()
        if not (self.company_id.iar_qr and self.move_type in ("out_invoice", "out_refund")
                and self.state == "posted"):
            return False
        url = self.get_base_url() + self.get_portal_url()
        return "/report/barcode/?barcode_type=QR&value=%s&width=140&height=140" % quote(url, safe="")
