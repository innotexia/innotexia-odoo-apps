from odoo.addons.web.tests.test_js import qunit_error_checker
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestOsmMapJs(HttpCase):
    def test_qunit_osm_map(self):
        self.browser_js(
            "/web/tests?mod=web&filter=innotexia_map_view",
            "",
            "",
            login="admin",
            timeout=300,
            error_checker=qunit_error_checker,
        )
