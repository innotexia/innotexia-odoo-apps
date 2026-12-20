from odoo import models


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _iar_company(self, report, docids):
        company = self.env.company
        if docids and report.model in self.env:
            docs = self.env[report.model].browse(docids)
            if "company_id" in docs._fields:
                try:
                    company = docs[:1].company_id or company
                except Exception:  # noqa: BLE001 - access or deleted record: keep the current company
                    pass
        return company

    def _iar_key(self, report, docids):
        """Context value that turns the bilingual rendering on, or False."""
        if report.report_type not in ("qweb-pdf", "qweb-html"):
            return False
        company = self._iar_company(report, docids)
        if not company.iar_enabled or not company.iar_lang2:
            return False
        if company.iar_scope == "selected" and report not in company.iar_report_ids:
            return False
        if not self.env["res.lang"].search_count([("code", "=", company.iar_lang2)]):
            return False
        fallback = company.partner_id.lang or "en_US"
        if fallback == company.iar_lang2:
            fallback = "en_US" if company.iar_lang2 != "en_US" else ""
        return "%s|%s|%s" % (company.iar_lang2, company.iar_style or "inline", fallback)

    def _render_qweb_html(self, report_ref, docids, data=None):
        if not self.env.context.get("iar_bilingual"):
            report = self._get_report(report_ref)
            key = self._iar_key(report, docids)
            if key:
                return super(IrActionsReport, self.with_context(iar_bilingual=key))._render_qweb_html(
                    report_ref, docids, data=data)
        return super()._render_qweb_html(report_ref, docids, data=data)
