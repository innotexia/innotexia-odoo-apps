import datetime as dt

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.addons.base.models.res_partner import _tz_get

WEEKDAYS = [
    ("0", "Monday"), ("1", "Tuesday"), ("2", "Wednesday"), ("3", "Thursday"),
    ("4", "Friday"), ("5", "Saturday"), ("6", "Sunday"),
]
ACTIVE_STATES = ("pending", "confirmed", "done", "no_show")


def overlaps(start, stop, other_start, other_stop, margin=dt.timedelta(0)):
    return start < other_stop + margin and other_start < stop + margin


class InnotexiaAppointmentSlot(models.Model):
    _name = "innotexia.appointment.slot"
    _description = "Appointment Opening Hours"
    _order = "weekday, hour_from"

    type_id = fields.Many2one("innotexia.appointment.type", required=True, ondelete="cascade")
    weekday = fields.Selection(WEEKDAYS, string="Day", required=True, default="0")
    hour_from = fields.Float(string="From", required=True, default=9.0)
    hour_to = fields.Float(string="To", required=True, default=12.0)

    @api.constrains("hour_from", "hour_to")
    def _check_hours(self):
        for slot in self:
            if not (0 <= slot.hour_from < slot.hour_to <= 24):
                raise ValidationError(_("Opening hours must be between 00:00 and 24:00, and start before they end."))


class InnotexiaAppointmentType(models.Model):
    _name = "innotexia.appointment.type"
    _description = "Appointment Type"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    published = fields.Boolean(
        string="Online booking", default=True,
        help="Customers can book this type on the public booking page.",
    )
    description = fields.Html(translate=True, sanitize=True, help="Shown to customers on the booking page.")
    duration = fields.Float(string="Duration", required=True, default=0.5, help="Duration of one appointment (hours).")
    slot_interval = fields.Float(
        string="Start every", default=0.0,
        help="Time between two possible start times. Leave empty to use the duration.",
    )
    buffer_minutes = fields.Integer(
        string="Break between appointments (min)", default=0,
        help="Free time kept before and after each appointment of the same resource.",
    )
    min_notice_hours = fields.Float(
        string="Minimum notice (hours)", default=2.0,
        help="Customers cannot book a slot that starts sooner than this.",
    )
    max_days = fields.Integer(string="Book up to (days ahead)", default=30)
    tz = fields.Selection(
        _tz_get, string="Timezone", required=True,
        default=lambda self: self.env.user.tz or self.env.company.partner_id.tz or "UTC",
        help="Timezone of the opening hours.",
    )
    location = fields.Char(translate=True, help="Address, room or video link sent to the customer.")
    resource_ids = fields.Many2many(
        "innotexia.appointment.resource", "innotexia_appointment_type_resource_rel", "type_id", "resource_id",
        string="Resources", help="People, rooms or equipment that can take this appointment.",
    )
    assign_mode = fields.Selection(
        [("auto", "Automatically"), ("choice", "Chosen by the customer")],
        string="Resource assignment", required=True, default="auto",
        help="Automatically: the first free resource is assigned. Chosen by the customer: the customer picks one.",
    )
    confirm_mode = fields.Selection(
        [("auto", "Confirmed at once"), ("manual", "Confirmed by the staff")],
        string="Confirmation", required=True, default="auto",
    )
    reminder_hours = fields.Integer(
        string="Reminder (hours before)", default=24,
        help="An email reminder is sent this many hours before the appointment. 0 = no reminder.",
    )
    slot_ids = fields.One2many("innotexia.appointment.slot", "type_id", string="Opening hours", copy=True)
    color = fields.Integer()
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    appointment_ids = fields.One2many("innotexia.appointment", "type_id", string="Appointments")
    appointment_count = fields.Integer(compute="_compute_appointment_count", string="Upcoming")
    booking_url = fields.Char(compute="_compute_booking_url", string="Booking link")

    @api.constrains("duration", "slot_interval", "buffer_minutes", "min_notice_hours", "max_days", "reminder_hours")
    def _check_values(self):
        for rec in self:
            if rec.duration <= 0:
                raise ValidationError(_("The duration must be positive."))
            if min(rec.slot_interval, rec.buffer_minutes, rec.min_notice_hours, rec.max_days,
                   rec.reminder_hours) < 0:
                raise ValidationError(_("Times and delays cannot be negative."))

    def _compute_appointment_count(self):
        data = self.env["innotexia.appointment"]._read_group(
            [("type_id", "in", self.ids), ("state", "in", ("pending", "confirmed")),
             ("start", ">=", fields.Datetime.now())],
            ["type_id"], ["__count"])
        counts = {type_.id: count for type_, count in data}
        for rec in self:
            rec.appointment_count = counts.get(rec.id, 0)

    def _compute_booking_url(self):
        for rec in self:
            rec.booking_url = "%s/book/%s" % (rec.get_base_url(), rec.id) if rec.id else False

    def action_open_booking_page(self):
        self.ensure_one()
        return {"type": "ir.actions.act_url", "url": "/book/%s" % self.id, "target": "new"}

    def action_view_appointments(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("innotexia_appointment.action_appointment")
        action["domain"] = [("type_id", "=", self.id)]
        action["context"] = {"default_type_id": self.id}
        return action

    # ------------------------------------------------------------------
    # Slot engine (public API, reused by other modules)
    # ------------------------------------------------------------------
    def _tz(self):
        try:
            return pytz.timezone(self.tz or "UTC")
        except pytz.UnknownTimeZoneError:
            return pytz.utc

    def _to_utc(self, local_naive):
        return self._tz().localize(local_naive).astimezone(pytz.utc).replace(tzinfo=None)

    def _to_local(self, utc_naive):
        return pytz.utc.localize(utc_naive).astimezone(self._tz()).replace(tzinfo=None)

    def _booking_window(self, date_from=None, date_to=None):
        """Bounds (UTC, naive) inside which customers may book now."""
        now = fields.Datetime.now().replace(microsecond=0)
        earliest = now + dt.timedelta(hours=self.min_notice_hours)
        latest = now + dt.timedelta(days=self.max_days or 0)
        start = max(date_from, earliest) if date_from else earliest
        stop = min(date_to, latest) if date_to else latest
        return start, stop

    def _candidate_starts(self, date_from, date_to):
        """Every possible start (UTC, naive) of the opening hours between two UTC datetimes."""
        self.ensure_one()
        length = dt.timedelta(hours=self.duration)
        step = dt.timedelta(hours=self.slot_interval or self.duration)
        if step <= dt.timedelta(0):
            return []
        day = self._to_local(date_from).date()
        last_day = self._to_local(date_to).date()
        starts = set()
        while day <= last_day:
            midnight = dt.datetime.combine(day, dt.time())
            for slot in self.slot_ids.filtered(lambda s, d=day: int(s.weekday) == d.weekday()):
                cursor = midnight + dt.timedelta(hours=slot.hour_from)
                end = midnight + dt.timedelta(hours=slot.hour_to)
                while cursor + length <= end:
                    start = self._to_utc(cursor)
                    if date_from <= start <= date_to:
                        starts.add(start)
                    cursor += step
            day += dt.timedelta(days=1)
        return sorted(starts)

    def _busy_intervals(self, resources, date_from, date_to, exclude=None):
        """{resource_id: [(start, stop), ...]} of appointments and linked users' busy calendar events."""
        busy = {res.id: [] for res in resources}
        if not resources:
            return busy
        domain = [("resource_id", "in", resources.ids), ("state", "in", ACTIVE_STATES),
                  ("start", "<", date_to), ("stop", ">", date_from)]
        if exclude:
            domain.append(("id", "not in", exclude.ids))
        appointments = self.env["innotexia.appointment"].sudo().search(domain)
        for appt in appointments:
            busy[appt.resource_id.id].append((appt.start, appt.stop))
        own_events = appointments.event_id
        if exclude:
            own_events |= exclude.sudo().event_id
        partners = resources.user_id.partner_id
        if partners:
            events = self.env["calendar.event"].sudo().search([
                ("partner_ids", "in", partners.ids), ("show_as", "=", "busy"),
                ("start", "<", date_to + dt.timedelta(days=1)), ("stop", ">", date_from - dt.timedelta(days=1)),
                ("id", "not in", own_events.ids),
            ])
            for event in events:
                if event.allday:
                    start = self._to_utc(dt.datetime.combine(event.start_date, dt.time()))
                    stop = self._to_utc(dt.datetime.combine(event.stop_date + dt.timedelta(days=1), dt.time()))
                else:
                    start, stop = event.start, event.stop
                for res in resources.filtered(lambda r, e=event: r.user_id.partner_id in e.partner_ids):
                    busy[res.id].append((start, stop))
        return busy

    def _get_free_slots(self, date_from=None, date_to=None, resource=None, exclude=None):
        """Free slots of this type.

        :param date_from, date_to: UTC naive datetimes (default: the booking window of the type)
        :param resource: restrict to one resource
        :param exclude: appointments to ignore (e.g. the one being moved)
        :return: list of {"start", "stop", "resource_ids"} sorted by start (UTC naive datetimes)
        """
        self.ensure_one()
        resources = resource or self.resource_ids
        resources = resources.filtered("active")
        start, stop = self._booking_window(date_from, date_to)
        if not resources or start >= stop:
            return []
        length = dt.timedelta(hours=self.duration)
        margin = dt.timedelta(minutes=self.buffer_minutes)
        busy = self._busy_intervals(resources, start - margin, stop + length + margin, exclude=exclude)
        slots = []
        for candidate in self._candidate_starts(start, stop):
            end = candidate + length
            free = [res.id for res in resources
                    if not any(overlaps(candidate, end, b_start, b_stop, margin) for b_start, b_stop in busy[res.id])]
            if free:
                slots.append({"start": candidate, "stop": end, "resource_ids": free})
        return slots

    def _pick_resource(self, free_ids, start):
        """Automatic assignment: the free resource with the fewest appointments that day."""
        resources = self.env["innotexia.appointment.resource"].browse(free_ids)
        day = self._to_local(start).date()
        day_from = self._to_utc(dt.datetime.combine(day, dt.time()))
        counts = dict(self.env["innotexia.appointment"].sudo()._read_group(
            [("resource_id", "in", resources.ids), ("state", "in", ("pending", "confirmed")),
             ("start", ">=", day_from), ("start", "<", day_from + dt.timedelta(days=1))],
            ["resource_id"], ["__count"]))
        return min(resources, key=lambda r: (counts.get(r, 0), r.sequence, r.id))

    def _lock_resources(self, resources):
        self.env.cr.execute(
            "SELECT id FROM innotexia_appointment_resource WHERE id IN %s FOR UPDATE", [tuple(resources.ids)])

    def _check_slot(self, start, resource=None, exclude=None):
        """Lock the resources, then return the resource to use for this start, or raise."""
        self.ensure_one()
        resources = resource or self.resource_ids
        if not resources:
            raise UserError(_("No resource can take this appointment."))
        self._lock_resources(resources)
        end = start + dt.timedelta(hours=self.duration)
        for slot in self._get_free_slots(start, end, resource=resources, exclude=exclude):
            if slot["start"] == start:
                return self._pick_resource(slot["resource_ids"], start)
        raise UserError(_("This time is no longer available. Please choose another one."))

    def _book(self, start, resource=None, partner=None, name=None, email=None, phone=None, notes=None):
        """Book a free slot (locks the resource, so the same slot cannot be booked twice).

        :param start: UTC naive datetime, one of the starts returned by _get_free_slots()
        :return: the new innotexia.appointment
        """
        self.ensure_one()
        resource = self._check_slot(start, resource=resource)
        Appointment = self.env["innotexia.appointment"].sudo()
        if not partner and email:
            partner = Appointment._find_or_create_partner(name, email, phone)
        return Appointment.create({
            "type_id": self.id,
            "resource_id": resource.id,
            "partner_id": partner.id if partner else False,
            "customer_name": name or (partner.name if partner else False),
            "email": email or (partner.email if partner else False),
            "phone": phone or (partner.phone if partner else False),
            "start": start,
            "notes": notes,
        })
