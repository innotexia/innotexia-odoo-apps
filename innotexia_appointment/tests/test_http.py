import re

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestBookingPages(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.resource = cls.env["innotexia.appointment.resource"].create({"name": "Desk"})
        cls.appt_type = cls.env["innotexia.appointment.type"].create({
            "name": "Web booking test",
            "duration": 1.0,
            "min_notice_hours": 0,
            "max_days": 30,
            "tz": "UTC",
            "resource_ids": [(6, 0, cls.resource.ids)],
            "slot_ids": [(0, 0, {"weekday": str(d), "hour_from": 0.0, "hour_to": 24.0}) for d in range(7)],
        })

    def get(self, url):
        resp = self.url_open(url)
        self.assertEqual(resp.status_code, 200, url)
        return resp.text

    def test_full_customer_flow(self):
        self.assertIn("Web booking test", self.get("/book"))
        page = self.get("/book/%s" % self.appt_type.id)
        start = re.findall(r"/details\?start=(\w+)", page)[1]
        form = self.get("/book/%s/details?start=%s" % (self.appt_type.id, start))
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', form).group(1)
        resp = self.url_open("/book/%s/confirm" % self.appt_type.id, data={
            "csrf_token": csrf, "start": start, "name": "Web Customer", "email": "web@example.com",
            "phone": "+22236000000", "notes": "From the web",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertIn("/book/manage/", resp.url)
        appt = self.env["innotexia.appointment"].search([("email", "=", "web@example.com")])
        self.assertEqual(len(appt), 1)
        self.assertEqual(appt.state, "confirmed")
        self.assertIn("Web Customer", resp.text)

        # The same slot is no longer offered and cannot be booked again.
        self.assertNotIn("start=%s" % start, self.get("/book/%s" % self.appt_type.id))
        resp = self.url_open("/book/%s/details?start=%s" % (self.appt_type.id, start))
        self.assertIn("error=taken", resp.url)

        # Move, then cancel, with the link of the email.
        token = appt.sudo().access_token
        move_page = self.get("/book/manage/%s/move" % token)
        new_start = re.findall(r"/move/confirm\?start=(\w+)", move_page)[2]
        confirm = self.get("/book/manage/%s/move/confirm?start=%s" % (token, new_start))
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', confirm).group(1)
        resp = self.url_open("/book/manage/%s/move/confirm" % token, data={"csrf_token": csrf, "start": new_start})
        self.assertIn("done=moved", resp.url)
        appt.invalidate_recordset()
        self.assertEqual(appt.start.strftime("%Y%m%dT%H%M%S"), new_start)
        resp = self.url_open("/book/manage/%s/cancel" % token, data={"csrf_token": csrf})
        self.assertIn("done=cancelled", resp.url)
        appt.invalidate_recordset()
        self.assertEqual(appt.state, "cancelled")

    def test_honeypot_and_errors(self):
        page = self.get("/book/%s" % self.appt_type.id)
        start = re.findall(r"/details\?start=(\w+)", page)[1]
        form = self.get("/book/%s/details?start=%s" % (self.appt_type.id, start))
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', form).group(1)
        resp = self.url_open("/book/%s/confirm" % self.appt_type.id, data={
            "csrf_token": csrf, "start": start, "name": "Bot", "email": "bot@example.com", "website_url": "x"})
        self.assertEqual(resp.status_code, 404)
        resp = self.url_open("/book/%s/confirm" % self.appt_type.id, data={
            "csrf_token": csrf, "start": start, "name": "", "email": ""})
        self.assertIn("Please enter your name", resp.text)
        self.assertFalse(self.env["innotexia.appointment"].search([("type_id", "=", self.appt_type.id)]))

    def test_unpublished_and_bad_token(self):
        self.appt_type.published = False
        self.assertEqual(self.url_open("/book/%s" % self.appt_type.id).status_code, 404)
        self.assertNotIn("Web booking test", self.get("/book"))
        self.assertEqual(self.url_open("/book/manage/%s" % ("0" * 32)).status_code, 404)
