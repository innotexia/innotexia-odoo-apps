import datetime as dt

from freezegun import freeze_time

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from .common import MONDAY, AppointmentCase


def at(hour, minute=0):
    return MONDAY.replace(hour=hour, minute=minute)


@tagged("post_install", "-at_install", "innotexia")
@freeze_time("2030-01-06 12:00:00")
class TestBooking(AppointmentCase):
    def test_book_creates_event_partner_and_mail(self):
        appt = self.appt_type._book(at(9), name="Jane Doe", email="Jane@Example.com", phone="+22236000000",
                                    notes="Hello")
        self.assertEqual(appt.state, "confirmed")
        self.assertEqual(appt.resource_id, self.res_a)
        self.assertEqual(appt.stop, at(10))
        self.assertTrue(appt.name.startswith("APT/"))
        self.assertEqual(appt.partner_id.email, "Jane@Example.com")
        self.assertIn(self.user_a.partner_id, appt.event_id.partner_ids)
        self.assertEqual(appt.event_id.start, at(9))
        self.assertTrue(self.mails(appt))
        self.assertEqual(len(appt.sudo().access_token), 32)
        # The same email finds the same customer.
        again = self.appt_type._book(at(10), name="Jane", email="jane@example.com")
        self.assertEqual(again.partner_id, appt.partner_id)

    def test_no_double_booking(self):
        self.appt_type._book(at(9), name="First", email="first@example.com")
        with self.assertRaises(UserError):
            self.appt_type._book(at(9), name="Second", email="second@example.com")

    def test_auto_assignment_balances(self):
        self.appt_type.resource_ids = [(6, 0, (self.res_a | self.res_b).ids)]
        first = self.appt_type._book(at(9), name="One", email="one@example.com")
        second = self.appt_type._book(at(9), name="Two", email="two@example.com")
        self.assertEqual(first.resource_id, self.res_a)
        self.assertEqual(second.resource_id, self.res_b)
        # Next slot goes to the least busy one: both have 1, so sequence order.
        third = self.appt_type._book(at(10), name="Three", email="three@example.com")
        self.assertEqual(third.resource_id, self.res_a)
        with self.assertRaises(UserError):
            self.appt_type._book(at(9), name="Four", email="four@example.com")

    def test_chosen_resource(self):
        self.appt_type.write({"resource_ids": [(6, 0, (self.res_a | self.res_b).ids)], "assign_mode": "choice"})
        appt = self.appt_type._book(at(9), resource=self.res_b, name="One", email="one@example.com")
        self.assertEqual(appt.resource_id, self.res_b)

    def test_slot_outside_opening_hours(self):
        with self.assertRaises(UserError):
            self.appt_type._book(at(13), name="Late", email="late@example.com")

    def test_backend_overlap_constraint(self):
        values = {"type_id": self.appt_type.id, "resource_id": self.res_a.id, "customer_name": "A"}
        self.env["innotexia.appointment"].create(dict(values, start=at(15)))
        with self.assertRaises(ValidationError):
            self.env["innotexia.appointment"].create(dict(values, start=at(15, 30)))
        # A cancelled appointment does not block.
        cancelled = self.env["innotexia.appointment"].create(dict(values, start=at(17), state="cancelled"))
        self.env["innotexia.appointment"].create(dict(values, start=at(17)))
        with self.assertRaises(ValidationError):
            cancelled.action_reset()

    def test_manual_confirmation(self):
        self.appt_type.confirm_mode = "manual"
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        self.assertEqual(appt.state, "pending")
        self.assertFalse(appt.event_id)
        # A pending request still blocks the slot.
        self.assertNotIn(at(9), self.starts())
        appt.action_confirm()
        self.assertEqual(appt.state, "confirmed")
        self.assertTrue(appt.event_id)

    def test_cancel_and_reschedule(self):
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        event = appt.event_id
        appt._reschedule(at(11))
        self.assertEqual(appt.start, at(11))
        self.assertEqual(appt.event_id, event)
        self.assertEqual(event.start, at(11))
        self.assertIn(at(9), self.starts())
        self.assertNotIn(at(11), self.starts())
        before = len(self.mails(appt))
        appt._public_cancel()
        self.assertEqual(appt.state, "cancelled")
        self.assertFalse(event.exists())
        self.assertGreater(len(self.mails(appt)), before)
        self.assertIn(at(11), self.starts())
        with self.assertRaises(UserError):
            appt._public_cancel()

    def test_reschedule_to_taken_slot(self):
        first = self.appt_type._book(at(9), name="One", email="one@example.com")
        self.appt_type._book(at(10), name="Two", email="two@example.com")
        with self.assertRaises(UserError):
            first._reschedule(at(10))
        # Moving inside its own slot is allowed (the appointment ignores itself).
        first._reschedule(at(9))

    def test_too_late_to_change(self):
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        self.appt_type.min_notice_hours = 48
        self.assertFalse(appt._can_be_changed())
        with self.assertRaises(UserError):
            appt._public_cancel()

    def test_token(self):
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        Appointment = self.env["innotexia.appointment"]
        self.assertEqual(Appointment._get_by_token(appt.sudo().access_token), appt)
        self.assertFalse(Appointment._get_by_token("0" * 32))
        self.assertFalse(Appointment._get_by_token("short"))
        self.assertFalse(Appointment._get_by_token(False))
        self.assertIn("/book/manage/", appt.manage_url)

    def test_public_quota(self):
        Appointment = self.env["innotexia.appointment"]
        for hour in (9, 10, 11):
            Appointment._check_public_quota("spam@example.com")
            self.appt_type._book(at(hour), name="Spam", email="spam@example.com")
        with self.assertRaises(UserError):
            Appointment._check_public_quota("SPAM@example.com")
        with self.assertRaises(UserError):
            Appointment._check_public_quota("not an email")

    def test_reminder(self):
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        Appointment = self.env["innotexia.appointment"]
        self.assertEqual(Appointment._cron_send_reminders(), 1)  # 21 h before, reminder at 24 h
        self.assertTrue(appt.reminder_sent)
        self.assertEqual(Appointment._cron_send_reminders(), 0)
        appt._reschedule(at(10))
        self.assertFalse(appt.reminder_sent)
        self.appt_type.reminder_hours = 0
        self.assertEqual(Appointment._cron_send_reminders(), 0)

    def test_when_display_uses_type_timezone(self):
        self.appt_type.tz = "Asia/Dubai"
        appt = self.env["innotexia.appointment"].create({
            "type_id": self.appt_type.id, "resource_id": self.res_a.id, "customer_name": "A", "start": at(9)})
        self.assertIn("13:00 - 14:00", appt.with_context(lang="en_US").when_display)

    def test_rights(self):
        staff = self.user_a
        outsider = new_test_user(self.env, login="appt_outsider", groups="base.group_user")
        appt = self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        self.assertEqual(appt.with_user(staff).customer_name, "Jane")
        appt.with_user(staff).action_done()
        with self.assertRaises(AccessError):
            self.appt_type.with_user(staff).write({"name": "Hacked"})
        with self.assertRaises(AccessError):
            appt.with_user(outsider).read(["customer_name"])
        with self.assertRaises(AccessError):
            appt.with_user(staff).unlink()

    def test_values_checked(self):
        with self.assertRaises(ValidationError):
            self.appt_type.duration = 0
        with self.assertRaises(ValidationError):
            self.appt_type.slot_ids[0].hour_to = 8
