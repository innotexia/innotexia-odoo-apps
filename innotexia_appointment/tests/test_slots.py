import datetime as dt

from freezegun import freeze_time

from odoo.tests import tagged

from .common import MONDAY, AppointmentCase


def at(hour, minute=0, day=MONDAY):
    return day.replace(hour=hour, minute=minute)


@tagged("post_install", "-at_install", "innotexia")
class TestSlots(AppointmentCase):
    @freeze_time("2030-01-06 12:00:00")
    def test_opening_hours(self):
        self.assertEqual(self.starts(), [at(9), at(10), at(11)])
        # Nothing on Tuesday: no opening hours that day.
        self.assertEqual(self.starts(day=MONDAY + dt.timedelta(days=1)), [])

    @freeze_time("2030-01-06 12:00:00")
    def test_interval(self):
        self.appt_type.slot_interval = 0.5
        self.assertEqual(self.starts(), [at(9), at(9, 30), at(10), at(10, 30), at(11)])

    @freeze_time("2030-01-06 12:00:00")
    def test_timezone(self):
        self.appt_type.tz = "Asia/Dubai"  # UTC+4, no daylight saving
        self.assertEqual(self.starts(day=MONDAY - dt.timedelta(hours=4)), [at(5), at(6), at(7)])

    @freeze_time("2030-01-07 09:30:00")
    def test_minimum_notice_and_past(self):
        self.appt_type.min_notice_hours = 1
        self.assertEqual(self.starts(), [at(11)])

    @freeze_time("2030-01-06 12:00:00")
    def test_horizon(self):
        self.appt_type.max_days = 0
        self.assertEqual(self.starts(), [])

    @freeze_time("2030-01-06 12:00:00")
    def test_booked_and_buffer(self):
        self.appt_type.write({"slot_interval": 0.5, "buffer_minutes": 30})
        self.appt_type._book(at(9), name="Jane", email="jane@example.com")
        # 9:00-10:00 taken, plus 30 min break: next start 10:30.
        self.assertEqual(self.starts(), [at(10, 30), at(11)])

    @freeze_time("2030-01-06 12:00:00")
    def test_calendar_event_blocks(self):
        self.env["calendar.event"].create({
            "name": "Dentist", "start": at(10), "stop": at(10, 30),
            "partner_ids": [(6, 0, self.user_a.partner_id.ids)], "show_as": "busy",
        })
        self.env["calendar.event"].create({
            "name": "Free time", "start": at(11), "stop": at(12),
            "partner_ids": [(6, 0, self.user_a.partner_id.ids)], "show_as": "free",
        })
        self.assertEqual(self.starts(), [at(9), at(11)])

    @freeze_time("2030-01-06 12:00:00")
    def test_all_day_event_blocks(self):
        self.env["calendar.event"].create({
            "name": "Holiday", "allday": True, "start_date": MONDAY.date(), "stop_date": MONDAY.date(),
            "partner_ids": [(6, 0, self.user_a.partner_id.ids)], "show_as": "busy",
        })
        self.assertEqual(self.starts(), [])

    @freeze_time("2030-01-06 12:00:00")
    def test_several_resources(self):
        self.appt_type.resource_ids = [(6, 0, (self.res_a | self.res_b).ids)]
        slots = self.slots()
        self.assertEqual(len(slots), 3)
        self.assertEqual(slots[0]["resource_ids"], [self.res_a.id, self.res_b.id])
        self.assertEqual(self.starts(resource=self.res_b), [at(9), at(10), at(11)])
        self.res_b.active = False
        self.assertEqual(self.slots()[0]["resource_ids"], [self.res_a.id])
