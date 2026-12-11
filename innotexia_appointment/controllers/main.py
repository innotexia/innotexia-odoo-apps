import datetime as dt

from werkzeug.exceptions import NotFound

from odoo import _, fields, http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.tools.misc import format_datetime

DAYS_SHOWN = 7
SLOT_FORMAT = "%Y%m%dT%H%M%S"


def slot_key(value):
    return value.strftime(SLOT_FORMAT)


def parse_slot(value):
    try:
        return dt.datetime.strptime(value or "", SLOT_FORMAT)
    except ValueError:
        return None


class InnotexiaAppointmentController(http.Controller):

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _get_type(self, type_id):
        appt_type = request.env["innotexia.appointment.type"].sudo().browse(type_id).exists()
        if not appt_type or not appt_type.published or not appt_type.active:
            raise NotFound()
        return appt_type

    def _get_resource(self, appt_type, resource_id):
        try:
            resource_id = int(resource_id or 0)
        except ValueError:
            return appt_type.resource_ids.browse()
        return appt_type.resource_ids.filtered(lambda r: r.id == resource_id)

    def _values(self, company, **values):
        lang_code = request.env.lang or "en_US"
        lang = request.env["res.lang"]._lang_get(lang_code)
        values.update({
            "company": company or request.env.company,
            "html_data": {"lang": lang_code.replace("_", "-"), "dir": (lang and lang.direction) or "ltr"},
            "slot_key": slot_key,
        })
        return values

    def _fmt(self, value, tz, pattern):
        return format_datetime(request.env, value, tz=tz, dt_format=pattern)

    def _week(self, appt_type, start_day, resource=None, exclude=None):
        """7 days of free slots, grouped by local day."""
        today = appt_type._to_local(fields.Datetime.now()).date()
        start_day = max(start_day or today, today)
        date_from = appt_type._to_utc(dt.datetime.combine(start_day, dt.time()))
        date_to = appt_type._to_utc(dt.datetime.combine(start_day + dt.timedelta(days=DAYS_SHOWN), dt.time()))
        slots = appt_type._get_free_slots(date_from, date_to, resource=resource or None, exclude=exclude)
        days = []
        for offset in range(DAYS_SHOWN):
            day = start_day + dt.timedelta(days=offset)
            noon = appt_type._to_utc(dt.datetime.combine(day, dt.time(12)))
            day_slots = [s for s in slots if appt_type._to_local(s["start"]).date() == day]
            days.append({
                "label": self._fmt(noon, appt_type.tz, "EEEE"),
                "date": self._fmt(noon, appt_type.tz, "d MMM"),
                "slots": [{"key": slot_key(s["start"]), "label": self._fmt(s["start"], appt_type.tz, "HH:mm")}
                          for s in day_slots],
            })
        last_day = today + dt.timedelta(days=appt_type.max_days)
        next_free = None
        if not slots:
            later = appt_type._get_free_slots(date_to, None, resource=resource or None, exclude=exclude)
            next_free = later and appt_type._to_local(later[0]["start"]).date()
        return {
            "days": days,
            "has_slots": bool(slots),
            "prev_day": (start_day - dt.timedelta(days=DAYS_SHOWN)).isoformat() if start_day > today else False,
            "next_day": (start_day + dt.timedelta(days=DAYS_SHOWN)).isoformat()
            if start_day + dt.timedelta(days=DAYS_SHOWN) <= last_day else False,
            "next_free": next_free and next_free.isoformat(),
            "next_free_label": next_free and self._fmt(
                appt_type._to_utc(dt.datetime.combine(next_free, dt.time(12))), appt_type.tz, "EEEE d MMMM"),
            "period": "%s - %s" % (
                self._fmt(date_from + dt.timedelta(hours=12), appt_type.tz, "d MMM"),
                self._fmt(date_to - dt.timedelta(hours=12), appt_type.tz, "d MMM y")),
        }

    @staticmethod
    def _parse_day(value):
        try:
            return dt.date.fromisoformat(value) if value else None
        except ValueError:
            return None

    def _slot_label(self, appt_type, start):
        stop = start + dt.timedelta(hours=appt_type.duration)
        return "%s, %s - %s" % (self._fmt(start, appt_type.tz, "EEEE d MMMM y"),
                                self._fmt(start, appt_type.tz, "HH:mm"), self._fmt(stop, appt_type.tz, "HH:mm"))

    def _is_free(self, appt_type, start, resource=None, exclude=None):
        stop = start + dt.timedelta(hours=appt_type.duration)
        return any(s["start"] == start for s in appt_type._get_free_slots(start, stop, resource=resource or None,
                                                                          exclude=exclude))

    # ------------------------------------------------------------------
    # Booking
    # ------------------------------------------------------------------
    @http.route("/book", type="http", auth="public", sitemap=False)
    def book_index(self, **kw):
        types = request.env["innotexia.appointment.type"].sudo().search([("published", "=", True)])
        return request.render("innotexia_appointment.page_index", self._values(
            types[:1].company_id, appointment_types=types))

    @http.route("/book/<int:type_id>", type="http", auth="public", sitemap=False)
    def book_type(self, type_id, day=None, resource=None, **kw):
        appt_type = self._get_type(type_id)
        res = self._get_resource(appt_type, resource) if appt_type.assign_mode == "choice" else None
        week = self._week(appt_type, self._parse_day(day), resource=res)
        return request.render("innotexia_appointment.page_type", self._values(
            appt_type.company_id, appt_type=appt_type, resource=res, week=week,
            error=kw.get("error") == "taken" and _("This time has just been taken. Please choose another one.")))

    @http.route("/book/<int:type_id>/details", type="http", auth="public", sitemap=False)
    def book_details(self, type_id, start=None, resource=None, **kw):
        appt_type = self._get_type(type_id)
        start_dt = parse_slot(start)
        res = self._get_resource(appt_type, resource) if appt_type.assign_mode == "choice" else None
        if not start_dt or not self._is_free(appt_type, start_dt, res):
            return request.redirect("/book/%s?error=taken" % appt_type.id)
        return request.render("innotexia_appointment.page_details", self._values(
            appt_type.company_id, appt_type=appt_type, resource=res, start=start,
            slot_label=self._slot_label(appt_type, start_dt), form={}, error=False))

    @http.route("/book/<int:type_id>/confirm", type="http", auth="public", methods=["POST"], sitemap=False)
    def book_confirm(self, type_id, start=None, resource=None, name="", email="", phone="", notes="",
                     website_url="", **kw):
        appt_type = self._get_type(type_id)
        start_dt = parse_slot(start)
        res = self._get_resource(appt_type, resource) if appt_type.assign_mode == "choice" else None
        if not start_dt:
            return request.redirect("/book/%s" % appt_type.id)
        form = {"name": name.strip(), "email": email.strip(), "phone": phone.strip(), "notes": notes.strip()}
        error = False
        if website_url:  # honeypot: hidden field filled by robots only
            raise NotFound()
        if not form["name"] or not form["email"]:
            error = _("Please enter your name and email address.")
        else:
            Appointment = request.env["innotexia.appointment"].sudo()
            try:
                Appointment._check_public_quota(form["email"])
                appointment = appt_type._book(start_dt, resource=res or None, name=form["name"], email=form["email"],
                                              phone=form["phone"] or None, notes=form["notes"] or None)
            except (UserError, ValidationError) as exc:
                request.env.cr.rollback()
                error = exc.args[0]
            else:
                return request.redirect("/book/manage/%s?new=1" % appointment.access_token)
        return request.render("innotexia_appointment.page_details", self._values(
            appt_type.company_id, appt_type=appt_type, resource=res, start=start,
            slot_label=self._slot_label(appt_type, start_dt), form=form, error=error))

    # ------------------------------------------------------------------
    # Manage (link in the emails)
    # ------------------------------------------------------------------
    def _get_appointment(self, token):
        appointment = request.env["innotexia.appointment"]._get_by_token(token)
        if not appointment:
            raise NotFound()
        return appointment

    @http.route("/book/manage/<string:token>", type="http", auth="public", sitemap=False)
    def manage(self, token, new=None, done=None, **kw):
        appointment = self._get_appointment(token)
        return request.render("innotexia_appointment.page_manage", self._values(
            appointment.company_id, appointment=appointment, token=token, new=bool(new), done=done,
            can_change=appointment._can_be_changed(), error=False))

    @http.route("/book/manage/<string:token>/cancel", type="http", auth="public", methods=["POST"], sitemap=False)
    def manage_cancel(self, token, **kw):
        appointment = self._get_appointment(token)
        try:
            appointment._public_cancel()
        except UserError as exc:
            return request.render("innotexia_appointment.page_manage", self._values(
                appointment.company_id, appointment=appointment, token=token, new=False, done=False,
                can_change=False, error=exc.args[0]))
        return request.redirect("/book/manage/%s?done=cancelled" % token)

    @http.route("/book/manage/<string:token>/move", type="http", auth="public", sitemap=False)
    def manage_move(self, token, day=None, **kw):
        appointment = self._get_appointment(token)
        if not appointment._can_be_changed():
            return request.redirect("/book/manage/%s" % token)
        appt_type = appointment.type_id
        res = appointment.resource_id if appt_type.assign_mode == "choice" else None
        week = self._week(appt_type, self._parse_day(day), resource=res, exclude=appointment)
        return request.render("innotexia_appointment.page_type", self._values(
            appointment.company_id, appt_type=appt_type, resource=res, week=week, move_token=token,
            appointment=appointment,
            error=kw.get("error") == "taken" and _("This time has just been taken. Please choose another one.")))

    @http.route("/book/manage/<string:token>/move/confirm", type="http", auth="public", methods=["GET", "POST"],
                sitemap=False)
    def manage_move_confirm(self, token, start=None, **kw):
        appointment = self._get_appointment(token)
        appt_type = appointment.type_id
        start_dt = parse_slot(start)
        res = appointment.resource_id if appt_type.assign_mode == "choice" else None
        if not start_dt or not appointment._can_be_changed() or \
                not self._is_free(appt_type, start_dt, res, exclude=appointment):
            return request.redirect("/book/manage/%s/move?error=taken" % token)
        if request.httprequest.method == "POST":
            try:
                appointment._reschedule(start_dt, resource=res)
            except (UserError, ValidationError):
                request.env.cr.rollback()
                return request.redirect("/book/manage/%s/move?error=taken" % token)
            return request.redirect("/book/manage/%s?done=moved" % token)
        return request.render("innotexia_appointment.page_move_confirm", self._values(
            appointment.company_id, appointment=appointment, token=token, start=start,
            slot_label=self._slot_label(appt_type, start_dt)))
