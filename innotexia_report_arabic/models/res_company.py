from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model
    def _iar_lang_selection(self):
        langs = self.env["res.lang"].with_context(active_test=False).search([], order="name")
        return [(lang.code, lang.name) for lang in langs]

    iar_enabled = fields.Boolean("Bilingual PDF Reports")
    iar_lang2 = fields.Selection("_iar_lang_selection", string="Second Language", default="ar_001")
    iar_style = fields.Selection(
        [("inline", "Same line (Invoice / فاتورة)"), ("stacked", "Under the text")],
        string="Layout", default="inline", required=True)
    iar_scope = fields.Selection(
        [("all", "All PDF reports"), ("selected", "Selected reports only")],
        string="Reports", default="all", required=True)
    iar_report_ids = fields.Many2many(
        "ir.actions.report", "iar_company_report_rel", "company_id", "report_id",
        string="Bilingual Reports", domain=[("report_type", "in", ("qweb-pdf", "qweb-html"))])
    iar_qr = fields.Boolean("QR Code to the Online Invoice")

    def _iar_install_lang(self, code):
        """Activate the language and load its translations (needed for the second texts)."""
        Lang = self.env["res.lang"].with_context(active_test=False)
        lang = Lang.search([("code", "=", code)], limit=1)
        if lang and not lang.active:
            Lang._activate_lang(code)
            self.env["ir.module.module"].search([("state", "=", "installed")])._update_translations(
                filter_lang=[code])

    @api.model
    def _iar_demo_setup(self):
        company = self.env.ref("base.main_company")
        company._iar_install_lang("ar_001")
        company.write({
            "iar_enabled": True,
            "iar_lang2": "ar_001",
            "iar_qr": True,
            "display_invoice_amount_total_words": True,
        })
