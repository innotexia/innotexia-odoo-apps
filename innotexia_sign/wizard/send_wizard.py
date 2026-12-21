from odoo import _, api, fields, models
from odoo.exceptions import UserError

from ..models import pdf_stamp
from ..models.compat import to_field

# Signature page added at the end of the document: one block per signer, two per row.
BLOCK_W, SIG_H, LINE_H = 0.40, 0.08, 0.03


class InnotexiaSignSendWizard(models.TransientModel):
    _name = "innotexia.sign.send.wizard"
    _description = "Send a Document for Signature"

    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    report_id = fields.Many2one("ir.actions.report", string="PDF Report", required=True,
                                domain="[('model', '=', res_model), ('report_type', '=', 'qweb-pdf')]")
    placement = fields.Selection([
        ("page", "Add a signature page"),
        ("template", "Use a template"),
        ("manual", "Place the fields myself"),
    ], default="page", required=True)
    template_id = fields.Many2one("innotexia.sign.template", string="Template")
    line_ids = fields.One2many("innotexia.sign.send.wizard.line", "wizard_id", string="Signers")
    sequential = fields.Boolean(string="Sign in Order", default=True)
    deadline = fields.Date()
    message = fields.Text(string="Message to Signers")

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        model = self.env.context.get("active_model") or res.get("res_model")
        res_id = self.env.context.get("active_id")
        if not model or not res_id:
            return res
        res.update(res_model=model, res_id=res_id)
        source = self.env["innotexia.sign.source"].search([("model", "=", model)], limit=1)
        report = source._default_report() if source else self.env["ir.actions.report"].search(
            [("model", "=", model), ("report_type", "=", "qweb-pdf")], limit=1)
        if report:
            res["report_id"] = report.id
        record = self.env[model].browse(res_id)
        partner = record.partner_id if "partner_id" in record._fields else self.env["res.partner"]
        if partner and partner._name == "res.partner":
            role = self.env.ref("innotexia_sign.role_customer", raise_if_not_found=False)
            res["line_ids"] = [(0, 0, {"partner_id": partner.commercial_partner_id.id if not partner.email
                                       else partner.id, "role_id": role.id if role else False})]
        return res

    def _record(self):
        return self.env[self.res_model].browse(self.res_id).exists()

    def _signature_page(self, roles):
        """A PDF page with one block (signature, name, date) per role, and the fields placed on it."""
        lines = []
        fields_vals = []
        for index, role in enumerate(roles):
            col, row = index % 2, index // 2
            x = 0.08 + col * 0.46
            y = 0.16 + row * 0.22
            fields_vals += [
                {"field_type": "signature", "role_id": role.id, "page": 0, "x": x, "y": y,
                 "width": BLOCK_W, "height": SIG_H, "required": True},
                {"field_type": "name", "role_id": role.id, "page": 0, "x": x, "y": y + SIG_H + 0.012,
                 "width": BLOCK_W, "height": LINE_H, "required": True},
                {"field_type": "date", "role_id": role.id, "page": 0, "x": x, "y": y + SIG_H + LINE_H + 0.02,
                 "width": BLOCK_W * 0.5, "height": LINE_H, "required": True},
            ]
            lines.append((x, y, role.name))
        return pdf_stamp.signature_page(self._record().display_name, lines, SIG_H, LINE_H, BLOCK_W), fields_vals

    def action_create(self):
        """Create the request; send it at once unless the fields are to be placed by hand."""
        self.ensure_one()
        record = self._record()
        if not record:
            raise UserError(_("The document no longer exists."))
        if not self.line_ids:
            raise UserError(_("Add at least one signer."))
        if len(self.line_ids) > 1 and len(self.line_ids.role_id) != len(self.line_ids):
            raise UserError(_("With several signers, give each one a different role."))
        pdf, _type = self.env["ir.actions.report"].with_context(force_report_rendering=True)._render_qweb_pdf(
            self.report_id.report_name, res_ids=record.ids)
        if not pdf or not pdf.startswith(b"%PDF"):
            raise UserError(_("The PDF of the document could not be generated."))
        field_cmds = []
        if self.placement == "page":
            roles = self.line_ids.role_id if len(self.line_ids) > 1 else self.line_ids.role_id[:1]
            if not roles:
                roles = self.env.ref("innotexia_sign.role_customer")
            page, fields_vals = self._signature_page(roles)
            pages = len(pdf_stamp.page_sizes(pdf)) + 1
            pdf = pdf_stamp.stamp(pdf, [], extra_pdfs=[page])
            for vals in fields_vals:
                vals["page"] = pages
                if len(self.line_ids) == 1:
                    vals["role_id"] = self.line_ids.role_id.id
                field_cmds.append((0, 0, vals))
        elif self.placement == "template":
            if not self.template_id:
                raise UserError(_("Choose a template."))
            pages = len(pdf_stamp.page_sizes(pdf))
            if any(f.page > pages for f in self.template_id.field_ids):
                raise UserError(_("The template has fields on pages that this document does not have."))
            field_cmds = [(0, 0, vals) for vals in self.template_id.field_ids._copy_values()]
        name = record.display_name
        request = self.env["innotexia.sign.request"].create({
            "name": name,
            "pdf": to_field(pdf),
            "pdf_name": "%s.pdf" % name.replace("/", "_"),
            "template_id": self.template_id.id if self.placement == "template" else False,
            "res_model": record._name,
            "res_id": record.id,
            "sequential": self.sequential,
            "deadline": self.deadline,
            "message": self.message,
            "field_ids": field_cmds,
            "signer_ids": [(0, 0, {"partner_id": line.partner_id.id, "role_id": line.role_id.id,
                                   "sequence": i}) for i, line in enumerate(self.line_ids, 1)],
        })
        if self.placement == "manual":
            return request.action_edit_fields()
        request.action_send()
        return request._open_form()


class InnotexiaSignSendWizardLine(models.TransientModel):
    _name = "innotexia.sign.send.wizard.line"
    _description = "Signer to Invite"
    _order = "id"

    wizard_id = fields.Many2one("innotexia.sign.send.wizard", required=True, ondelete="cascade")
    partner_id = fields.Many2one("res.partner", string="Contact", required=True)
    role_id = fields.Many2one("innotexia.sign.role", string="Role")
