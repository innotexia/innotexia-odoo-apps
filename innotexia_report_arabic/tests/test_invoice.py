from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.tests import tagged


@tagged("post_install", "-at_install", "innotexia")
class TestInvoice(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("ar_001")
        cls.company = cls.env.company
        cls.company.write({
            "iar_enabled": True,
            "iar_lang2": "ar_001",
            "iar_qr": True,
            "display_invoice_amount_total_words": True,
        })

    def test_arabic_amount_to_text(self):
        mru = self.env.ref("base.MRU")
        self.assertEqual(mru.with_context(lang="ar_001").amount_to_text(1250.4),
                         "فقط ألف ومئتان وخمسون أوقية وخمسان لا غير")
        # other languages keep the standard Odoo text
        self.assertNotIn("فقط", mru.with_context(lang="en_US").amount_to_text(12))

    def test_invoice_report(self):
        invoice = self.init_invoice("out_invoice", partner=self.partner_a, amounts=[1000.0], post=True)
        html = self.env["ir.actions.report"]._render_qweb_html("account.account_invoices", invoice.ids)[0]
        html = html.decode() if isinstance(html, bytes) else str(html)
        self.assertIn("iar_words_second", html)
        self.assertIn("لا غير", html)
        self.assertIn("/report/barcode/?barcode_type=QR", html)
        self.assertIn("iar_qr", html)

    def test_no_qr_on_draft_or_when_off(self):
        draft = self.init_invoice("out_invoice", partner=self.partner_a, amounts=[10.0])
        self.assertFalse(draft._iar_qr_src())
        posted = self.init_invoice("out_invoice", partner=self.partner_a, amounts=[10.0], post=True)
        self.assertTrue(posted._iar_qr_src())
        self.company.iar_qr = False
        self.assertFalse(posted._iar_qr_src())

    def test_settings_preview(self):
        settings = self.env["res.config.settings"].create({})
        action = settings.action_iar_preview()
        self.assertIn(action["type"], ("ir.actions.report", "ir.actions.client"))
