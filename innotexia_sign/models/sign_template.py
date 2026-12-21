from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .pdf_stamp import page_sizes
from .compat import from_field, to_field


class InnotexiaSignTemplate(models.Model):
    _name = "innotexia.sign.template"
    _description = "Signature Template"
    _inherit = ["mail.thread"]
    _order = "name, id"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    pdf = fields.Binary(string="PDF", attachment=True, required=True)
    pdf_name = fields.Char(string="File Name")
    page_count = fields.Integer(compute="_compute_page_count", store=True)
    field_ids = fields.One2many("innotexia.sign.field", "template_id", string="Fields", copy=True)
    field_count = fields.Integer(compute="_compute_field_count")
    role_ids = fields.Many2many("innotexia.sign.role", compute="_compute_field_count", string="Roles")
    request_ids = fields.One2many("innotexia.sign.request", "template_id")
    request_count = fields.Integer(compute="_compute_request_count")
    message = fields.Text(string="Message to Signers", translate=True)

    @api.depends("pdf")
    def _compute_page_count(self):
        for template in self:
            template.page_count = 0
            if template.pdf:
                try:
                    template.page_count = len(page_sizes(from_field(template.pdf)))
                except Exception:  # noqa: BLE001 - a broken PDF is reported by the constraint below
                    template.page_count = 0

    @api.constrains("pdf")
    def _check_pdf(self):
        for template in self:
            if template.pdf and not template.page_count:
                raise UserError(_("The file is not a readable PDF."))

    @api.depends("field_ids", "field_ids.role_id")
    def _compute_field_count(self):
        for template in self:
            template.field_count = len(template.field_ids)
            template.role_ids = template.field_ids.role_id

    def _compute_request_count(self):
        for template in self:
            template.request_count = len(template.request_ids)

    def action_edit_fields(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": "/sign/editor/template/%s" % self.id, "target": "self"}

    def action_new_request(self):
        self.ensure_one()
        request = self.env["innotexia.sign.request"].create({
            "name": self.name,
            "template_id": self.id,
            "pdf": self.pdf,
            "pdf_name": self.pdf_name,
            "message": self.message,
            "field_ids": [(0, 0, vals) for vals in self.field_ids._copy_values()],
            "signer_ids": [(0, 0, {"role_id": role.id, "sequence": i}) for i, role in enumerate(self.role_ids, 1)],
        })
        return request._open_form()

    def action_view_requests(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("innotexia_sign.action_sign_request")
        action["domain"] = [("template_id", "=", self.id)]
        action["context"] = {"default_template_id": self.id}
        return action

    @api.model
    def _isg_demo_setup(self):
        """Demo: a two-page service contract template, one request waiting, one signed."""
        from . import pdf_stamp
        if self.search_count([("name", "=", "Service contract")]):
            return
        lines = ["This agreement is made between YourCompany (the Provider) and the Customer.", "",
                 "1. Services. The Provider installs and maintains the software described in Annex A.",
                 "2. Price. The Customer pays the monthly fee shown on the quotation.",
                 "3. Duration. Twelve months, renewed unless cancelled one month in advance.",
                 "4. Confidentiality. Both parties keep confidential information secret.", ""] * 3
        page1 = pdf_stamp.simple_pdf(lines, title="Service contract")
        page2 = pdf_stamp.simple_pdf(["Signatures", "", "For the Customer:", "", "", "", "", "", "Send me the newsletter:",
                                      "", "", "", "For the Provider:"], title="Service contract - signatures")
        pdf = pdf_stamp.stamp(page1, [], extra_pdfs=[page2])
        customer = self.env.ref("innotexia_sign.role_customer")
        company = self.env.ref("innotexia_sign.role_company")
        template = self.create({
            "name": "Service contract",
            "pdf": to_field(pdf),
            "pdf_name": "service_contract.pdf",
            "message": "Please review and sign the service contract.",
            "field_ids": [
                (0, 0, {"field_type": "initials", "role_id": customer.id, "page": 1,
                        "x": 0.80, "y": 0.90, "width": 0.10, "height": 0.05}),
                (0, 0, {"field_type": "signature", "role_id": customer.id, "page": 2,
                        "x": 0.08, "y": 0.13, "width": 0.34, "height": 0.07}),
                (0, 0, {"field_type": "name", "role_id": customer.id, "page": 2,
                        "x": 0.45, "y": 0.165, "width": 0.30, "height": 0.03}),
                (0, 0, {"field_type": "date", "role_id": customer.id, "page": 2,
                        "x": 0.78, "y": 0.165, "width": 0.16, "height": 0.03}),
                (0, 0, {"field_type": "checkbox", "role_id": customer.id, "page": 2, "required": False,
                        "label": "Send me the newsletter", "x": 0.33, "y": 0.205, "width": 0.03, "height": 0.022}),
                (0, 0, {"field_type": "signature", "role_id": company.id, "page": 2,
                        "x": 0.08, "y": 0.30, "width": 0.34, "height": 0.07}),
                (0, 0, {"field_type": "name", "role_id": company.id, "page": 2,
                        "x": 0.45, "y": 0.335, "width": 0.30, "height": 0.03}),
            ],
        })
        partner = self.env.ref("base.res_partner_2", raise_if_not_found=False) or self.env.user.partner_id
        admin = self.env.ref("base.partner_admin", raise_if_not_found=False) or self.env.user.partner_id
        for name in ("Service contract - %s" % partner.name, "Service contract - renewal"):
            action = template.action_new_request()
            request = self.env["innotexia.sign.request"].browse(action["res_id"])
            request.name = name
            request.user_id = self.env.ref("base.user_admin", raise_if_not_found=False) or self.env.user
            customer_line = request.signer_ids.filtered(lambda s: s.role_id == customer)
            customer_line.partner_id = partner
            request.signer_ids.filtered(lambda s: s.role_id == company).partner_id = admin
            customer_line.sequence = 1
            if name.endswith(partner.name):
                request.action_send()
        return template
