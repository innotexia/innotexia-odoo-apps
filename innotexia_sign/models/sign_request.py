import base64
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from . import pdf_stamp
from .compat import from_field, to_field

_logger = logging.getLogger(__name__)

STATES = [
    ("draft", "Draft"),
    ("sent", "Waiting for Signatures"),
    ("signed", "Signed"),
    ("refused", "Refused"),
    ("expired", "Expired"),
    ("canceled", "Canceled"),
]


class InnotexiaSignRequest(models.Model):
    _name = "innotexia.sign.request"
    _description = "Signature Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(string="Document", required=True, tracking=True)
    reference = fields.Char(readonly=True, copy=False, default="/")
    state = fields.Selection(STATES, default="draft", required=True, tracking=True, copy=False, index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    user_id = fields.Many2one("res.users", string="Responsible", default=lambda self: self.env.user, tracking=True)
    template_id = fields.Many2one("innotexia.sign.template", ondelete="set null")
    pdf = fields.Binary(string="PDF to Sign", attachment=True, copy=True)
    pdf_name = fields.Char(string="File Name")
    page_count = fields.Integer(compute="_compute_page_count", store=True)
    original_hash = fields.Char(string="SHA-256 of the Original", readonly=True, copy=False)
    signed_pdf = fields.Binary(string="Signed PDF", attachment=True, readonly=True, copy=False)
    signed_pdf_name = fields.Char(readonly=True, copy=False)
    signed_hash = fields.Char(string="SHA-256 of the Signed PDF", readonly=True, copy=False)
    signed_on = fields.Datetime(readonly=True, copy=False)
    field_ids = fields.One2many("innotexia.sign.field", "request_id", string="Fields", copy=True)
    field_count = fields.Integer(compute="_compute_counts")
    signer_ids = fields.One2many("innotexia.sign.signer", "request_id", string="Signers", copy=True)
    signed_count = fields.Integer(compute="_compute_counts")
    signer_count = fields.Integer(compute="_compute_counts")
    progress = fields.Char(compute="_compute_counts")
    sequential = fields.Boolean(string="Sign in Order", default=True,
                                help="Each signer receives the link after the previous one has signed.")
    deadline = fields.Date(tracking=True)
    reminder_days = fields.Integer(string="Remind Every (Days)", default=3,
                                   help="Send the link again to signers who have not signed yet. 0: never.")
    otp_required = fields.Boolean(string="Code by E-mail",
                                  help="The signer must type a code received by e-mail before signing.")
    message = fields.Text(string="Message to Signers")
    cc_partner_ids = fields.Many2many("res.partner", string="Copy To",
                                      help="Receive the signed document, without signing.")
    res_model = fields.Char(string="Source Model", readonly=True, copy=False)
    res_id = fields.Many2oneReference(string="Source Record", model_field="res_model", readonly=True, copy=False)
    source_name = fields.Char(compute="_compute_source_name")

    # ------------------------------------------------------------------ computes
    @api.depends("pdf")
    def _compute_page_count(self):
        for request in self:
            request.page_count = 0
            if request.pdf:
                try:
                    request.page_count = len(pdf_stamp.page_sizes(from_field(request.pdf)))
                except Exception:  # noqa: BLE001
                    request.page_count = 0

    @api.depends("field_ids", "signer_ids.state")
    def _compute_counts(self):
        for request in self:
            request.field_count = len(request.field_ids)
            request.signer_count = len(request.signer_ids)
            request.signed_count = len(request.signer_ids.filtered(lambda s: s.state == "signed"))
            request.progress = "%s / %s" % (request.signed_count, request.signer_count)

    def _compute_source_name(self):
        for request in self:
            record = request._source_record()
            request.source_name = record.display_name if record else False

    def _source_record(self):
        self.ensure_one()
        if self.res_model and self.res_id and self.res_model in self.env:
            record = self.env[self.res_model].browse(self.res_id).exists()
            return record
        return None

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("reference", "/") == "/":
                vals["reference"] = self.env["ir.sequence"].next_by_code("innotexia.sign.request") or "/"
        return super().create(vals_list)

    def _compute_display_name(self):
        for request in self:
            request.display_name = "%s - %s" % (request.reference, request.name) if request.reference else request.name

    # ------------------------------------------------------------------ helpers
    def _open_form(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": self.id,
                "view_mode": "form", "target": "current"}

    def _fields_for_signer(self, signer):
        """Fields filled by ``signer``: same role, or no role for the first signer (or a single signer: all)."""
        self.ensure_one()
        signers = self.signer_ids.sorted("sequence")
        if len(signers) == 1:
            return self.field_ids
        first = signers[:1]
        return self.field_ids.filtered(
            lambda f: (f.role_id and f.role_id == signer.role_id) or (not f.role_id and signer == first))

    def _check_ready(self):
        for request in self:
            if not request.pdf or not request.page_count:
                raise UserError(_("Add the PDF to sign."))
            if not request.signer_ids:
                raise UserError(_("Add at least one signer."))
            if request.signer_ids.filtered(lambda s: not s.partner_id.email):
                raise UserError(_("Each signer needs a contact with an e-mail address."))
            if not request.field_ids:
                raise UserError(_("Place at least one field on the document."))
            if len(request.signer_ids) > 1:
                roles = request.signer_ids.role_id
                if len(roles) != len(request.signer_ids):
                    raise UserError(_("With several signers, give each one a different role."))
                orphan = request.field_ids.filtered(lambda f: f.role_id and f.role_id not in roles)
                if orphan:
                    raise UserError(_("Some fields belong to a role without a signer: %s.",
                                      ", ".join(orphan.role_id.mapped("name"))))
            for signer in request.signer_ids:
                if not request._fields_for_signer(signer):
                    raise UserError(_("%s has no field to fill.", signer.partner_id.display_name))
            if any(f.page > request.page_count for f in request.field_ids):
                raise UserError(_("A field is on a page that the PDF does not have."))

    # ------------------------------------------------------------------ actions
    def action_edit_fields(self):
        self.ensure_one()
        if self.state != "draft":
            raise UserError(_("Fields can only be changed before sending."))
        return {"type": "ir.actions.act_url", "url": "/sign/editor/request/%s" % self.id, "target": "self"}

    def action_send(self):
        self._check_ready()
        for request in self:
            if request.state != "draft":
                raise UserError(_("Only a draft request can be sent."))
            request.original_hash = pdf_stamp.sha256(from_field(request.pdf))
            request.signer_ids.write({"state": "waiting"})
            request.signer_ids._reset_token()
            request.state = "sent"
            followers = request.signer_ids.partner_id | request.cc_partner_ids
            request.message_subscribe(partner_ids=request.user_id.partner_id.ids)
            request.message_post(body=_("Sent for signature to %s.", ", ".join(followers.mapped("display_name"))))
            source = request._source_record()
            if source and hasattr(source, "message_post"):
                source.message_post(body=_("Sent for signature: %s.", request.display_name))
            request._activate_next_signers()
        return True

    def action_cancel(self):
        for request in self:
            if request.state in ("signed", "canceled"):
                continue
            request.state = "canceled"
            request.signer_ids.filtered(lambda s: s.state in ("waiting", "to_sign")).write({"state": "waiting"})
        return True

    def action_reset_draft(self):
        for request in self:
            if request.state not in ("canceled", "refused", "expired"):
                raise UserError(_("Only a canceled, refused or expired request can go back to draft."))
            request.signer_ids.value_ids.sudo().unlink()
            request.signer_ids.write({"state": "waiting", "signed_on": False, "refuse_reason": False})
            request.state = "draft"
        return True

    def action_send_reminder(self):
        for request in self.filtered(lambda r: r.state == "sent"):
            request.signer_ids.filtered(lambda s: s.state == "to_sign")._send_invitation(reminder=True)
        return True

    def action_preview(self):
        """Open the signing page of the first signer who has to sign (for the sender)."""
        self.ensure_one()
        signer = self.signer_ids.filtered(lambda s: s.state == "to_sign")[:1]
        if not signer:
            raise UserError(_("Nobody has to sign right now."))
        return {"type": "ir.actions.act_url", "url": signer._sign_path(), "target": "new"}

    def action_download_signed(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "target": "self",
                "url": "/web/content/%s/%s/signed_pdf/%s?download=true" % (self._name, self.id, self.signed_pdf_name)}

    # ------------------------------------------------------------------ flow
    def _activate_next_signers(self):
        self.ensure_one()
        waiting = self.signer_ids.filtered(lambda s: s.state == "waiting").sorted("sequence")
        if self.sequential:
            if self.signer_ids.filtered(lambda s: s.state == "to_sign"):
                return
            to_activate = waiting[:1]
        else:
            to_activate = waiting
        to_activate.write({"state": "to_sign"})
        to_activate._send_invitation()

    def _signer_done(self, signer):
        self.ensure_one()
        self.message_post(body=_("Signed by %s.", signer.partner_id.display_name))
        if all(s.state == "signed" for s in self.signer_ids):
            self._finalize()
        else:
            self._activate_next_signers()

    def _signer_refused(self, signer):
        self.ensure_one()
        self.state = "refused"
        body = _("Refused by %(name)s: %(reason)s", name=signer.partner_id.display_name,
                 reason=signer.refuse_reason or "-")
        self.message_post(body=body, partner_ids=self.user_id.partner_id.ids)
        self.activity_schedule("mail.mail_activity_data_todo", user_id=self.user_id.id or self.env.uid,
                               summary=_("Signature refused"), note=body)

    def isg_png_uri(self, value):
        """data: URI of a stored PNG (base64 up to 19, raw bytes in 20)."""
        raw = from_field(value)
        return "data:image/png;base64," + base64.b64encode(raw).decode() if raw else ""

    def _stamp_items(self):
        self.ensure_one()
        items = []
        for value in self.signer_ids.value_ids:
            field = value.field_id
            item = {"page": field.page, "x": field.x, "y": field.y, "w": field.width, "h": field.height,
                    "kind": field.field_type, "text": value.value or ""}
            if value.image:
                item["image"] = from_field(value.image)
            if item["text"] or item.get("image"):
                items.append(item)
        return items

    def _render_audit_pdf(self):
        self.ensure_one()
        report = self.env.ref("innotexia_sign.action_report_sign_audit")
        try:
            pdf, _type = self.env["ir.actions.report"].with_context(force_report_rendering=True)._render_qweb_pdf(
                report.report_name, res_ids=self.ids)
            if pdf and pdf.startswith(b"%PDF"):
                return pdf
        except Exception:  # noqa: BLE001 - wkhtmltopdf missing or broken: plain audit page
            _logger.warning("Signature audit page: wkhtmltopdf failed, plain page used", exc_info=True)
        lines = ["%s  %s" % (_("Document:"), self.display_name),
                 "%s  %s" % (_("Original SHA-256:"), self.original_hash), ""]
        for signer in self.signer_ids.sorted("sequence"):
            lines += ["%s (%s)" % (signer.partner_id.display_name, signer.partner_id.email or ""),
                      "  %s %s  IP %s" % (_("Signed on"), fields.Datetime.to_string(signer.signed_on), signer.ip or ""),
                      "  %s" % (signer.user_agent or "")[:110], ""]
        return pdf_stamp.simple_pdf(lines, title=_("Signature certificate"))

    def _finalize(self):
        self.ensure_one()
        self.signed_on = fields.Datetime.now()
        original = from_field(self.pdf)
        final = pdf_stamp.stamp(original, self._stamp_items(), extra_pdfs=[self._render_audit_pdf()])
        name = (self.pdf_name or self.name or "document").rsplit(".", 1)[0]
        self.write({
            "signed_pdf": to_field(final),
            "signed_pdf_name": "%s - signed.pdf" % name,
            "signed_hash": pdf_stamp.sha256(final),
            "state": "signed",
        })
        attachment = self.env["ir.attachment"].create({
            "name": self.signed_pdf_name, "raw": final, "mimetype": "application/pdf",
            "res_model": self._name, "res_id": self.id,
        })
        self.message_post(body=_("Signed by everyone. The signed document is attached."),
                          attachment_ids=attachment.ids)
        source = self._source_record()
        if source and hasattr(source, "message_post"):
            source_attachment = attachment.copy({"res_model": source._name, "res_id": source.id})
            source.message_post(body=_("Signed document: %s.", self.display_name),
                                attachment_ids=source_attachment.ids)
        template = self.env.ref("innotexia_sign.mail_template_sign_completed", raise_if_not_found=False)
        if template:
            for signer in self.signer_ids:
                template.send_mail(signer.id, email_values={"attachment_ids": attachment.ids})
            for partner in self.cc_partner_ids - self.signer_ids.partner_id:
                template.send_mail(self.signer_ids[:1].id, email_values={
                    "attachment_ids": attachment.ids, "recipient_ids": [(6, 0, partner.ids)], "email_to": False})

    # ------------------------------------------------------------------ cron
    @api.model
    def _cron_reminders(self):
        today = fields.Date.context_today(self)
        for request in self.search([("state", "=", "sent")]):
            if request.deadline and request.deadline < today:
                request.state = "expired"
                request.message_post(body=_("The deadline has passed: the request has expired."))
                continue
            if request.reminder_days <= 0:
                continue
            limit = fields.Datetime.now() - timedelta(days=request.reminder_days)
            due = request.signer_ids.filtered(
                lambda s: s.state == "to_sign" and (s.last_sent or fields.Datetime.now()) <= limit)
            due._send_invitation(reminder=True)
