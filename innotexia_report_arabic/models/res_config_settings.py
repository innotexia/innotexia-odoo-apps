from odoo import _, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    iar_enabled = fields.Boolean(related="company_id.iar_enabled", readonly=False)
    iar_lang2 = fields.Selection(related="company_id.iar_lang2", readonly=False)
    iar_style = fields.Selection(related="company_id.iar_style", readonly=False)
    iar_scope = fields.Selection(related="company_id.iar_scope", readonly=False)
    iar_report_ids = fields.Many2many(related="company_id.iar_report_ids", readonly=False)
    iar_qr = fields.Boolean(related="company_id.iar_qr", readonly=False)

    def set_values(self):
        super().set_values()
        company = self.company_id
        if company.iar_enabled and company.iar_lang2:
            company._iar_install_lang(company.iar_lang2)

    def action_iar_preview(self):
        """Print the last customer invoice (or any invoice) to see the result."""
        self.ensure_one()
        move = self.env["account.move"].search(
            [("company_id", "=", self.company_id.id), ("move_type", "in", ("out_invoice", "out_refund"))],
            order="state desc, id desc", limit=1)
        if not move:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {"type": "warning", "message": _("Create a customer invoice first.")},
            }
        return self.env.ref("account.account_invoices").report_action(move)
