import datetime as dt
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import consteq, email_normalize
from odoo.tools.misc import format_datetime

from .appointment_type import ACTIVE_STATES

MAX_PUBLIC_OPEN_BOOKINGS = 3


class InnotexiaAppointment(models.Model):
    _name = "innotexia.appointment"
    _description = "Appointment"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start desc, id desc"

    name = fields.Char(string="Reference", readonly=True, copy=False, default="/")
    type_id = fields.Many2one("innotexia.appointment.type", string="Appointment type", required=True,
                              tracking=True, index=True)
    resource_id = fields.Many2one("innotexia.appointment.resource", string="Resource", required=True,
                                  tracking=True, index=True,
                                  domain="[('id', 'in', allowed_resource_ids)]")
    allowed_resource_ids = fields.Many2many(related="type_id.resource_ids")
    user_id = fields.Many2one(related="resource_id.user_id", string="Staff user", store=True, index=True)
    partner_id = fields.Many2one("res.partner", string="Customer", tracking=True, index=True)
    customer_name = fields.Char(string="Name", required=True, tracking=True)
    email = fields.Char(tracking=True)
    phone = fields.Char()
    start = fields.Datetime(required=True, tracking=True, index=True)
    stop = fields.Datetime(string="End", compute="_compute_stop", store=True, readonly=False, required=True,
                           precompute=True)
    state = fields.Selection(
        [("pending", "To confirm"), ("confirmed", "Confirmed"), ("done", "Done"),
         ("no_show", "No show"), ("cancelled", "Cancelled")],
        string="Status", required=True, default="pending", tracking=True, index=True, copy=False,
    )
    notes = fields.Text(string="Customer notes")
    location = fields.Char(related="type_id.location")
    event_id = fields.Many2one("calendar.event", string="Calendar event", readonly=True, copy=False)
    access_token = fields.Char(copy=False, readonly=True, groups="base.group_system")
    reminder_sent = fields.Boolean(readonly=True, copy=False)
    company_id = fields.Many2one("res.company", related="type_id.company_id", store=True, index=True)
    color = fields.Integer(related="resource_id.color")
    when_display = fields.Char(string="When", compute="_compute_when_display")
    manage_url = fields.Char(compute="_compute_manage_url")

    @api.depends("start", "type_id.duration")
    def _compute_stop(self):
        for appt in self:
            if appt.start and appt.type_id:
                appt.stop = appt.start + dt.timedelta(hours=appt.type_id.duration)
            elif not appt.stop:
                appt.stop = appt.start

    @api.depends("start", "stop", "type_id.tz")
    @api.depends_context("lang")
    def _compute_when_display(self):
        for appt in self:
            if not appt.start:
                appt.when_display = False
                continue
            tz = appt.type_id.tz or "UTC"
            day = format_datetime(self.env, appt.start, tz=tz, dt_format="EEEE d MMMM y")
            begin = format_datetime(self.env, appt.start, tz=tz, dt_format="HH:mm")
            end = format_datetime(self.env, appt.stop, tz=tz, dt_format="HH:mm")
            appt.when_display = "%s, %s - %s (%s)" % (day, begin, end, tz)

    def _compute_manage_url(self):
        for appt in self:
            token = appt.sudo().access_token
            appt.manage_url = "%s/book/manage/%s" % (appt.get_base_url(), token) if token else False

    @api.constrains("start", "stop", "resource_id", "state")
    def _check_overlap(self):
        for appt in self:
            if appt.stop <= appt.start:
                raise ValidationError(_("The appointment must end after it starts."))
            if appt.state not in ACTIVE_STATES:
                continue
            clash = self.sudo().search([
                ("id", "!=", appt.id), ("resource_id", "=", appt.resource_id.id),
                ("state", "in", ACTIVE_STATES), ("start", "<", appt.stop), ("stop", ">", appt.start),
            ], limit=1)
            if clash:
                raise ValidationError(_(
                    "%(resource)s already has the appointment %(ref)s at this time.",
                    resource=appt.resource_id.display_name, ref=clash.name))

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    @api.model
    def _find_or_create_partner(self, name, email, phone=None):
        normalized = email_normalize(email or "")
        Partner = self.env["res.partner"].sudo()
        partner = normalized and Partner.search([("email_normalized", "=", normalized)], limit=1)
        if not partner:
            partner = Partner.create({"name": name or email, "email": email, "phone": phone,
                                      "lang": self.env.lang if self.env.lang in dict(
                                          self.env["res.lang"].get_installed()) else False})
        return partner

    @api.model_create_multi
    def create(self, vals_list):
        types = self.env["innotexia.appointment.type"]
        for vals in vals_list:
            appt_type = types.browse(vals.get("type_id"))
            if not vals.get("name") or vals["name"] == "/":
                vals["name"] = self.env["ir.sequence"].sudo().next_by_code("innotexia.appointment") or "/"
            vals.setdefault("state", "confirmed" if appt_type.confirm_mode == "auto" else "pending")
            if not vals.get("partner_id") and vals.get("email"):
                vals["partner_id"] = self._find_or_create_partner(
                    vals.get("customer_name"), vals["email"], vals.get("phone")).id
            if vals.get("partner_id") and not vals.get("customer_name"):
                vals["customer_name"] = self.env["res.partner"].browse(vals["partner_id"]).name
            vals["access_token"] = uuid.uuid4().hex
        appointments = super().create(vals_list)
        for appt in appointments:
            if appt.partner_id:
                appt.message_subscribe(partner_ids=appt.partner_id.ids)
            if appt.state == "confirmed":
                appt._sync_event()
            appt._send_mail("innotexia_appointment.mail_template_appointment_booked")
        return appointments

    @api.onchange("partner_id")
    def _onchange_partner_id(self):
        if self.partner_id:
            self.customer_name = self.partner_id.name
            self.email = self.partner_id.email
            self.phone = self.partner_id.phone

    def write(self, vals):
        moved = {"start", "stop", "resource_id"} & set(vals)
        res = super().write(vals)
        if moved or "state" in vals:
            for appt in self:
                if appt.state == "confirmed":
                    appt._sync_event()
                elif appt.state in ("cancelled", "pending") and appt.event_id:
                    appt._remove_event()
        if moved and not self.env.context.get("appointment_no_mail"):
            for appt in self.filtered(lambda a: a.state in ("pending", "confirmed")):
                appt.reminder_sent = False
                appt._send_mail("innotexia_appointment.mail_template_appointment_booked")
        return res

    def unlink(self):
        self.filtered("event_id")._remove_event()
        return super().unlink()

    @api.depends("name", "customer_name")
    def _compute_display_name(self):
        for appt in self:
            appt.display_name = " - ".join(p for p in (appt.name, appt.customer_name) if p and p != "/")

    # ------------------------------------------------------------------
    # Calendar
    # ------------------------------------------------------------------
    def _event_values(self):
        self.ensure_one()
        partners = self.resource_id.user_id.partner_id
        return {
            "name": "%s - %s" % (self.type_id.name, self.customer_name),
            "start": self.start,
            "stop": self.stop,
            "allday": False,
            "location": self.type_id.location or False,
            "description": "%s\n%s\n%s\n%s" % (self.name, self.email or "", self.phone or "", self.notes or ""),
            "user_id": self.resource_id.user_id.id or self.env.user.id,
            "partner_ids": [(6, 0, partners.ids)],
            "show_as": "busy",
        }

    def _sync_event(self):
        for appt in self.sudo():
            values = appt._event_values()
            if appt.event_id:
                appt.event_id.write(values)
            else:
                appt.event_id = self.env["calendar.event"].sudo().with_context(
                    mail_create_nosubscribe=True).create(values)

    def _remove_event(self):
        events = self.sudo().event_id
        self.sudo().write({"event_id": False})
        events.unlink()

    # ------------------------------------------------------------------
    # Mails
    # ------------------------------------------------------------------
    def _send_mail(self, xmlid):
        if self.env.context.get("appointment_no_mail"):
            return
        template = self.env.ref(xmlid, raise_if_not_found=False)
        for appt in self.filtered(lambda a: a.email or a.partner_id.email):
            if template:
                template.sudo().send_mail(appt.id, email_layout_xmlid="mail.mail_notification_light")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------
    def action_confirm(self):
        for appt in self.filtered(lambda a: a.state == "pending"):
            appt.state = "confirmed"
            appt._send_mail("innotexia_appointment.mail_template_appointment_booked")
        return True

    def action_done(self):
        self.filtered(lambda a: a.state in ("pending", "confirmed")).write({"state": "done"})
        return True

    def action_no_show(self):
        self.filtered(lambda a: a.state in ("pending", "confirmed")).write({"state": "no_show"})
        return True

    def action_cancel(self):
        to_cancel = self.filtered(lambda a: a.state in ("pending", "confirmed"))
        to_cancel.write({"state": "cancelled"})
        to_cancel._send_mail("innotexia_appointment.mail_template_appointment_cancelled")
        return True

    def action_reset(self):
        self.filtered(lambda a: a.state in ("cancelled", "no_show", "done")).write({"state": "pending"})
        return True

    def action_send_confirmation(self):
        self._send_mail("innotexia_appointment.mail_template_appointment_booked")
        return True

    # ------------------------------------------------------------------
    # Public access (booking page, links in emails)
    # ------------------------------------------------------------------
    @api.model
    def _get_by_token(self, token):
        if not token or len(token) != 32:
            return self.browse()
        appt = self.sudo().search([("access_token", "=", token)], limit=1)
        if appt and consteq(appt.access_token, token):
            return appt
        return self.browse()

    def _can_be_changed(self):
        """Customers may cancel or move until the minimum notice of the type."""
        self.ensure_one()
        limit = fields.Datetime.now() + dt.timedelta(hours=self.type_id.min_notice_hours)
        return self.state in ("pending", "confirmed") and self.start > limit

    def _public_cancel(self):
        self.ensure_one()
        if not self._can_be_changed():
            raise UserError(_("This appointment can no longer be cancelled online. Please contact us."))
        self.message_post(body=_("Cancelled by the customer."))
        return self.action_cancel()

    def _reschedule(self, start, resource=None):
        """Move to another free slot (same type), with the same double-booking protection as _book()."""
        self.ensure_one()
        if not self._can_be_changed():
            raise UserError(_("This appointment can no longer be moved online. Please contact us."))
        new_resource = self.type_id._check_slot(start, resource=resource, exclude=self)
        self.write({"start": start, "resource_id": new_resource.id})
        self.message_post(body=_("Moved by the customer to %s.", self.when_display))
        return True

    @api.model
    def _check_public_quota(self, email):
        """Anti-spam for the public page: a few upcoming appointments per email address at most."""
        normalized = email_normalize(email or "")
        if not normalized:
            raise UserError(_("Please enter a valid email address."))
        count = self.sudo().search_count([("partner_id.email_normalized", "=", normalized),
                                          ("state", "in", ("pending", "confirmed")),
                                          ("start", ">=", fields.Datetime.now())])
        if count >= MAX_PUBLIC_OPEN_BOOKINGS:
            raise UserError(_("You already have several upcoming appointments with this email address. "
                              "Please contact us to book more."))

    # ------------------------------------------------------------------
    # Reminders
    # ------------------------------------------------------------------
    @api.model
    def _cron_send_reminders(self):
        now = fields.Datetime.now()
        candidates = self.search([("state", "=", "confirmed"), ("reminder_sent", "=", False),
                                  ("start", ">", now), ("start", "<", now + dt.timedelta(days=8))])
        due = candidates.filtered(lambda a: a.type_id.reminder_hours
                                  and a.start <= now + dt.timedelta(hours=a.type_id.reminder_hours))
        for appt in due:
            appt._send_mail("innotexia_appointment.mail_template_appointment_reminder")
            appt.reminder_sent = True
        return len(due)
