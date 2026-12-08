from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestMapPoints(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env["res.partner"]
        cls.located = Partner.create({
            "name": "Located Co", "city": "Lyon", "function": "Shop",
            "partner_latitude": 45.76, "partner_longitude": 4.83,
        })
        cls.unlocated = Partner.create({"name": "Unlocated Co", "city": "Nantes"})
        cls.partners = cls.located | cls.unlocated
        cls.user = new_test_user(
            cls.env, login="inx_map_user", groups="base.group_user,innotexia_map_view.group_map_view_user"
        )
        cls.manager = new_test_user(
            cls.env, login="inx_map_manager",
            groups="base.group_user,innotexia_map_view.group_map_view_manager",
        )

    def _points(self, env=None, **kw):
        env = env or self.env
        kw.setdefault("latitude", "partner_latitude")
        kw.setdefault("longitude", "partner_longitude")
        return env["res.partner"].innotexia_map_points(
            domain=[("id", "in", self.partners.ids)], **kw
        )

    def test_points_and_missing(self):
        data = self._points(fields=["function", "city", "not_a_field"])
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["missing"], 1)
        self.assertEqual(len(data["points"]), 1)
        point = data["points"][0]
        self.assertEqual(point["id"], self.located.id)
        self.assertEqual((point["lat"], point["lng"]), (45.76, 4.83))
        self.assertEqual([v["value"] for v in point["values"]], ["Shop", "Lyon"])
        self.assertTrue(data["tiles"]["url"].startswith("https://"))

    def test_limit_reports_total(self):
        data = self._points(limit=1)
        self.assertEqual(data["shown"], 1)
        self.assertEqual(data["total"], 2)

    def test_res_partner_mode(self):
        self.user.partner_id.write({"partner_latitude": 1.5, "partner_longitude": 2.5})
        data = self.env["res.users"].innotexia_map_points(
            domain=[("id", "=", self.user.id)], res_partner="partner_id"
        )
        self.assertEqual(data["points"][0]["id"], self.user.id)
        self.assertEqual(data["points"][0]["lat"], 1.5)

    def test_bad_arguments(self):
        with self.assertRaises(UserError):
            self.env["res.users"].innotexia_map_points(res_partner="company_id")
        with self.assertRaises(UserError):
            self.env["res.partner"].innotexia_map_points(latitude="nope", longitude="partner_longitude")

    def test_can_geocode_depends_on_group(self):
        self.assertFalse(self._points(env=self.env(user=self.user))["can_geocode"])
        self.assertTrue(self._points(env=self.env(user=self.manager))["can_geocode"])

    def test_geocode_requires_manager(self):
        with self.assertRaises(AccessError):
            self.env(user=self.user)["res.partner"].innotexia_map_geocode(
                domain=[("id", "in", self.partners.ids)]
            )
