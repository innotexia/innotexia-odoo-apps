import datetime as dt

from odoo.tests import TransactionCase, new_test_user

MONDAY = dt.datetime(2030, 1, 7)  # a Monday


class AppointmentCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.user_a = new_test_user(cls.env, login="appt_staff_a", name="Staff A",
                                   groups="base.group_user,innotexia_appointment.group_appointment_user")
        cls.user_b = new_test_user(cls.env, login="appt_staff_b", name="Staff B",
                                   groups="base.group_user,innotexia_appointment.group_appointment_user")
        Resource = cls.env["innotexia.appointment.resource"]
        cls.res_a = Resource.create({"name": "Resource A", "user_id": cls.user_a.id, "sequence": 1})
        cls.res_b = Resource.create({"name": "Resource B", "user_id": cls.user_b.id, "sequence": 2})
        cls.room = Resource.create({"name": "Room", "kind": "room", "sequence": 3})
        cls.appt_type = cls.env["innotexia.appointment.type"].create({
            "name": "Test consultation",
            "duration": 1.0,
            "min_notice_hours": 0,
            "max_days": 60,
            "tz": "UTC",
            "resource_ids": [(6, 0, cls.res_a.ids)],
            "slot_ids": [(0, 0, {"weekday": "0", "hour_from": 9.0, "hour_to": 12.0})],
        })

    def slots(self, appt_type=None, day=MONDAY, resource=None):
        appt_type = appt_type or self.appt_type
        return appt_type._get_free_slots(day, day + dt.timedelta(days=1), resource=resource)

    def starts(self, appt_type=None, day=MONDAY, resource=None):
        return [s["start"] for s in self.slots(appt_type, day, resource)]

    def mails(self, appointment):
        return self.env["mail.mail"].sudo().search([("model", "=", "innotexia.appointment"),
                                                    ("res_id", "=", appointment.id)])
