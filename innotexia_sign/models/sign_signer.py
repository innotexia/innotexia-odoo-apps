import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from . import pdf_stamp
from .compat import get_param, to_field

OTP_MINUTES = 10
OTP_MAX_ATTEMPTS = 5


class InnotexiaSignSigner(models.Model):
    _name = "innotexia.sign.signer"
    _description = "Signer"
    _order = "request_id, sequence, id"
    _rec_name = "partner_id"

    request_id = fields.Many2one("innotexia.sign.request", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one(related="request_id.company_id", store=True)
    partner_id = fields.Many2one("res.partner", string="Contact", ondelete="restrict")
    email = fields.Char(related="partner_id.email")
    role_id = fields.Many2one("innotexia.sign.role", string="Role", ondelete="set null")
    sequence = fields.Integer(default=1)
    state = fields.Selection([
        ("waiting", "Waiting"),
        ("to_sign", "To Sign"),
        ("signed", "Signed"),
        ("refused", "Refused"),
    ], default="waiting", required=True, copy=False)
    access_token = fields.Char(copy=False, groups="base.group_system,innotexia_sign.group_sign_user")
    signed_on = fields.Datetime(readonly=True, copy=False)
    ip = fields.Char(string="IP Address", readonly=True, copy=False)
    user_agent = fields.Char(string="Browser", readonly=True, copy=False)
    refuse_reason = fields.Text(readonly=True, copy=False)
    last_sent = fields.Datetime(string="Last E-mail", readonly=True, copy=False)
    otp_hash = fields.Char(copy=False, groups="base.group_system")
    otp_expiration = fields.Datetime(copy=False, groups="base.group_system")
    otp_attempts = fields.Integer(copy=False, groups="base.group_system")
    value_ids = fields.One2many("innotexia.sign.value", "signer_id", copy=False)
    sign_url = fields.Char(compute="_compute_sign_url")

    def _compute_sign_url(self):
        base = self.get_base_url() if self else ""
        for signer in self:
            signer.sign_url = base + signer._sign_path() if signer.id else False

    def _sign_path(self):
        self.ensure_one()
        return "/sign/%s/%s" % (self.id, self.sudo().access_token or "")

    def _reset_token(self):
        for signer in self.sudo():
            signer.access_token = uuid.uuid4().hex + secrets.token_hex(8)

    @api.model
    def _from_token(self, signer_id, token):
        """The signer for a public link, or an empty recordset. Constant-time token check."""
        signer = self.sudo().browse(int(signer_id)).exists()
        if not signer or not signer.access_token or not token:
            return self.browse()
        if not hmac.compare_digest(signer.access_token, str(token)):
            return self.browse()
        return signer

    def _send_invitation(self, reminder=False):
        template = self.env.ref("innotexia_sign.mail_template_sign_invitation", raise_if_not_found=False)
        for signer in self:
            if template and signer.partner_id.email:
                template.with_context(isg_reminder=reminder).send_mail(signer.id)
            signer.sudo().last_sent = fields.Datetime.now()
            if reminder:
                signer.request_id.message_post(body=_("Reminder sent to %s.", signer.partner_id.display_name))

    # ------------------------------------------------------------------ one-time code
    def _otp_digest(self, code):
        secret = get_param(self.env, "database.secret", "")
        return hmac.new(secret.encode(), ("%s:%s" % (self.id, code)).encode(), hashlib.sha256).hexdigest()

    def _send_otp(self):
        self.ensure_one()
        signer = self.sudo()
        code = "%06d" % secrets.randbelow(1000000)
        signer.write({"otp_hash": signer._otp_digest(code), "otp_attempts": 0,
                      "otp_expiration": fields.Datetime.now() + timedelta(minutes=OTP_MINUTES)})
        template = self.env.ref("innotexia_sign.mail_template_sign_otp")
        template.with_context(isg_otp_code=code).send_mail(signer.id, force_send=True)
        return True

    def _check_otp(self, code):
        signer = self.sudo()
        if not signer.otp_hash or not signer.otp_expiration or signer.otp_expiration < fields.Datetime.now():
            raise UserError(_("The code has expired. Ask for a new one."))
        if signer.otp_attempts >= OTP_MAX_ATTEMPTS:
            raise UserError(_("Too many wrong codes. Ask for a new one."))
        if not code or not hmac.compare_digest(signer.otp_hash, signer._otp_digest(str(code).strip())):
            signer.otp_attempts += 1
            raise UserError(_("Wrong code."))
        signer.otp_hash = False

    # ------------------------------------------------------------------ signing
    def _check_can_act(self):
        self.ensure_one()
        if self.request_id.state != "sent" or self.state != "to_sign":
            raise UserError(_("This document cannot be signed anymore."))

    def _submit(self, values, ip=None, user_agent=None, otp=None):
        """values: {field_id: {"value": str, "image": data URL or None}}."""
        self.ensure_one()
        signer = self.sudo()
        signer._check_can_act()
        request = signer.request_id
        if request.otp_required:
            signer._check_otp(otp)
        my_fields = request._fields_for_signer(signer)
        commands = []
        for field in my_fields:
            data = values.get(str(field.id)) or values.get(field.id) or {}
            text = (data.get("value") or "").strip()[:500]
            image = None
            if data.get("image"):
                try:
                    image = to_field(pdf_stamp.decode_png(data["image"]))
                except ValueError as error:
                    raise ValidationError(_("The drawing of a field could not be read.")) from error
            if field.field_type == "checkbox":
                text = "1" if text in ("1", "true", "on", "yes") else ""
                image = None
            if field.field_type in ("signature", "initials") and not image:
                text = ""
            if field.required and not (text or image):
                raise ValidationError(_("Fill in every required field."))
            if text or image:
                commands.append((0, 0, {"field_id": field.id, "value": text, "image": image}))
        signer.value_ids.unlink()
        signer.write({
            "value_ids": commands,
            "state": "signed",
            "signed_on": fields.Datetime.now(),
            "ip": (ip or "")[:64],
            "user_agent": (user_agent or "")[:300],
        })
        request._signer_done(signer)
        return True

    def _refuse(self, reason, ip=None, user_agent=None):
        self.ensure_one()
        signer = self.sudo()
        signer._check_can_act()
        signer.write({"state": "refused", "refuse_reason": (reason or "").strip()[:1000],
                      "ip": (ip or "")[:64], "user_agent": (user_agent or "")[:300]})
        signer.request_id._signer_refused(signer)
        return True


class InnotexiaSignValue(models.Model):
    _name = "innotexia.sign.value"
    _description = "Filled Field"

    signer_id = fields.Many2one("innotexia.sign.signer", required=True, ondelete="cascade", index=True)
    field_id = fields.Many2one("innotexia.sign.field", required=True, ondelete="cascade")
    value = fields.Char()
    image = fields.Binary(attachment=True)
