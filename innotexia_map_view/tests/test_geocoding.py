from unittest.mock import MagicMock, patch

import requests

from odoo.tests import TransactionCase, tagged

GEOCODER = "odoo.addons.innotexia_map_view.models.geocoder"


def _response(payload):
    response = MagicMock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


@tagged("post_install", "-at_install", "innotexia")
class TestGeocoding(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.country = cls.env.ref("base.fr")
        cls.partner = cls.env["res.partner"].create({
            "name": "Geo Test", "street": "1 Test Street", "zip": "69001",
            "city": "Lyon", "country_id": cls.country.id,
        })

    def setUp(self):
        super().setUp()
        # Never wait nor hit the network in tests.
        self.sleep = self.startPatcher(patch(f"{GEOCODER}.time.sleep"))
        self.get = self.startPatcher(patch(f"{GEOCODER}.requests.get"))

    def test_new_address_is_queued(self):
        self.assertEqual(self.partner.inx_geo_state, "todo")

    def test_success_writes_coordinates_and_hash(self):
        self.get.return_value = _response([{"lat": "45.7640", "lon": "4.8357"}])
        self.partner._inx_geocode()
        self.assertEqual(self.partner.inx_geo_state, "done")
        self.assertAlmostEqual(self.partner.partner_latitude, 45.764)
        self.assertAlmostEqual(self.partner.partner_longitude, 4.8357)
        self.assertEqual(self.partner.inx_geo_hash, self.partner._inx_address_hash())
        params = self.get.call_args.kwargs["params"]
        headers = self.get.call_args.kwargs["headers"]
        self.assertEqual(params["city"], "Lyon")
        self.assertEqual(params["limit"], 1)
        self.assertIn("InnotexiaMapView", headers["User-Agent"])

    def test_not_found_falls_back_then_marks(self):
        self.get.return_value = _response([])
        self.partner._inx_geocode()
        self.assertEqual(self.get.call_count, 2)  # with street, then city only
        self.assertNotIn("street", self.get.call_args.kwargs["params"])
        self.assertEqual(self.partner.inx_geo_state, "not_found")

    def test_network_error_is_logged(self):
        self.get.side_effect = requests.ConnectionError("offline")
        with self.assertLogs(GEOCODER, level="WARNING"):
            self.partner._inx_geocode()
        self.assertEqual(self.partner.inx_geo_state, "error")
        self.assertFalse(self.partner.partner_latitude)

    def test_rate_limit_sleeps_between_calls(self):
        self.get.return_value = _response([{"lat": "1", "lon": "2"}])
        geocoder = self.env["innotexia.geocoder"]
        geocoder._geocode(city="Lyon")
        geocoder._geocode(city="Paris")
        self.assertTrue(self.sleep.called)
        self.assertLessEqual(self.sleep.call_args.args[0], 1.0)

    def test_unchanged_address_not_requeued(self):
        self.get.return_value = _response([{"lat": "1", "lon": "2"}])
        self.partner._inx_geocode()
        self.partner.write({"city": "Lyon"})
        self.assertEqual(self.partner.inx_geo_state, "done")
        self.partner.write({"city": "Paris"})
        self.assertEqual(self.partner.inx_geo_state, "todo")

    def test_no_address_no_call(self):
        partner = self.env["res.partner"].create({"name": "No address"})
        self.assertFalse(partner.inx_geo_state)
        partner._inx_geocode()
        self.get.assert_not_called()

    def test_cron_respects_setting_and_batch(self):
        others = self.env["res.partner"].create([
            {"name": f"Batch {i}", "city": "Lyon"} for i in range(3)
        ])
        self.env["res.partner"].search([("inx_geo_state", "=", "todo"), ("id", "not in", others.ids)]).write(
            {"inx_geo_state": False}
        )
        self.get.return_value = _response([{"lat": "1", "lon": "2"}])
        self.env["res.partner"]._cron_inx_geocode()
        self.get.assert_not_called()

        icp = self.env["ir.config_parameter"].sudo()
        icp.set_param("innotexia_map_view.auto_geocode", "True")
        icp.set_param("innotexia_map_view.batch_size", "2")
        self.env["res.partner"]._cron_inx_geocode()
        self.assertEqual(len(others.filtered(lambda p: p.inx_geo_state == "done")), 2)

    def test_geocode_from_map_queues_the_rest(self):
        partners = self.env["res.partner"].create([
            {"name": f"Map {i}", "city": "Lyon"} for i in range(3)
        ])
        self.get.return_value = _response([{"lat": "1", "lon": "2"}])
        with patch("odoo.addons.innotexia_map_view.models.base.GEOCODE_NOW", 2):
            result = self.env["res.partner"].innotexia_map_geocode(domain=[("id", "in", partners.ids)])
        self.assertEqual(result, {"located": 2, "failed": 0, "queued": 1})

    def test_button_returns_notification(self):
        self.get.return_value = _response([{"lat": "1", "lon": "2"}])
        action = self.partner.action_inx_geocode()
        self.assertEqual(action["tag"], "display_notification")
        self.assertEqual(action["params"]["type"], "success")
