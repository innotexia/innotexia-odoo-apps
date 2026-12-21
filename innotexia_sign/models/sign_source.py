from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from .compat import get_param, set_param

DEFAULT_SOURCES = ["sale.order", "account.move", "purchase.order", "stock.picking"]
DONE_PARAM = "innotexia_sign.default_sources"


class InnotexiaSignSource(models.Model):
    """A kind of Odoo document that can be sent for signature (adds 'Send for Signature' to its Action menu)."""

    _name = "innotexia.sign.source"
    _description = "Document Type to Sign"
    _order = "model_id"

    model_id = fields.Many2one("ir.model", string="Document Type", required=True, ondelete="cascade",
                               domain=[("transient", "=", False)])
    model = fields.Char(related="model_id.model", store=True)
    report_id = fields.Many2one("ir.actions.report", string="PDF Report", ondelete="set null",
                                domain="[('model', '=', model), ('report_type', '=', 'qweb-pdf')]",
                                help="Empty: the first PDF report of the document.")
    action_id = fields.Many2one("ir.actions.act_window", readonly=True, ondelete="set null")

    _sql_constraints = [("model_unique", "unique(model_id)", "This document type is already in the list.")]

    @api.constrains("model_id")
    def _check_model(self):
        for source in self:
            if not self.env["ir.actions.report"].sudo().search_count(
                    [("model", "=", source.model_id.model), ("report_type", "=", "qweb-pdf")]):
                raise ValidationError(_("%s has no PDF report.", source.model_id.name))

    def _sync_action(self):
        for source in self.sudo():
            vals = {
                "name": _("Send for Signature"),
                "res_model": "innotexia.sign.send.wizard",
                "view_mode": "form",
                "target": "new",
                "binding_model_id": source.model_id.id,
                "binding_view_types": "form,list",
                "context": "{'default_res_model': '%s'}" % source.model_id.model,
            }
            if source.action_id:
                source.action_id.write(vals)
            else:
                source.action_id = self.env["ir.actions.act_window"].sudo().create(vals)

    @api.model_create_multi
    def create(self, vals_list):
        sources = super().create(vals_list)
        sources._sync_action()
        return sources

    def write(self, vals):
        res = super().write(vals)
        if "model_id" in vals:
            self._sync_action()
        return res

    def unlink(self):
        actions = self.sudo().action_id
        res = super().unlink()
        actions.unlink()
        return res

    def _default_report(self):
        self.ensure_one()
        return self.report_id or self.env["ir.actions.report"].sudo().search(
            [("model", "=", self.model), ("report_type", "=", "qweb-pdf")], order="id", limit=1)

    @api.model
    def _install_defaults(self):
        """Add the usual documents once (at install, then when Sales, Invoicing... are installed later).

        Models already handled are remembered, so a type removed by the user does not come back."""
        done = set(filter(None, (get_param(self.env, DONE_PARAM) or "").split(",")))
        existing = set(self.sudo().search([]).mapped("model"))
        todo = [m for m in DEFAULT_SOURCES if m not in done and m in self.env]
        for model in todo:
            ir_model = self.env["ir.model"]._get(model)
            if not ir_model or not self.env["ir.actions.report"].sudo().search_count(
                    [("model", "=", model), ("report_type", "=", "qweb-pdf")]):
                continue
            if model not in existing:
                self.sudo().create({"model_id": ir_model.id})
            done.add(model)
        if todo:
            set_param(self.env, DONE_PARAM, ",".join(sorted(done)))


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    @api.model_create_multi
    def create(self, vals_list):
        reports = super().create(vals_list)
        if any(r.report_type == "qweb-pdf" and r.model in DEFAULT_SOURCES for r in reports):
            self.env["innotexia.sign.source"]._install_defaults()
        return reports
