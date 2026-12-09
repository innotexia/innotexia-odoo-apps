from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestViewArch(TransactionCase):
    def _create(self, model, arch):
        return self.env["ir.ui.view"].create({
            "name": "test osm map",
            "model": model,
            "type": "osm_map",
            "arch": arch,
        })

    def test_valid_coordinates(self):
        view = self._create(
            "res.partner",
            '<osm_map latitude="partner_latitude" longitude="partner_longitude"><field name="name"/></osm_map>',
        )
        self.assertEqual(view.type, "osm_map")

    def test_valid_res_partner(self):
        view = self._create("res.users", '<osm_map res_partner="partner_id"/>')
        self.assertEqual(view.type, "osm_map")

    def test_missing_location_attributes(self):
        with self.assertRaises(ValidationError):
            self._create("res.partner", "<osm_map/>")

    def test_both_modes_rejected(self):
        with self.assertRaises(ValidationError):
            self._create(
                "res.users",
                '<osm_map res_partner="partner_id" latitude="id" longitude="id"/>',
            )

    def test_res_partner_must_be_m2o_partner(self):
        with self.assertRaises(ValidationError):
            self._create("res.users", '<osm_map res_partner="company_id"/>')

    def test_coordinates_must_be_float(self):
        with self.assertRaises(ValidationError):
            self._create("res.partner", '<osm_map latitude="name" longitude="partner_longitude"/>')

    def test_unknown_attribute_and_child(self):
        with self.assertRaises(ValidationError):
            self._create("res.users", '<osm_map res_partner="partner_id" zoom="3"/>')
        with self.assertRaises(ValidationError):
            self._create("res.users", '<osm_map res_partner="partner_id"><div/></osm_map>')

    def test_get_views_returns_arch(self):
        result = self.env["res.partner"].get_views([(False, "osm_map")])
        self.assertIn("osm_map", result["views"])
        self.assertIn("partner_latitude", result["models"]["res.partner"])  # 17.0: fields dict directly
