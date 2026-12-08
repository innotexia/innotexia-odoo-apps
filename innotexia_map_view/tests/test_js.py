from odoo.tests import HttpCase, tagged


def _hoot_hash(text):
    value = 0
    for char in text:
        value = (value << 5) - value + ord(char)
        value &= 0xFFFFFFFF
    return f"{value:08x}"


@tagged("post_install", "-at_install", "innotexia")
class TestOsmMapJs(HttpCase):
    def test_hoot_osm_map(self):
        suite = _hoot_hash("@innotexia_map_view")
        self.browser_js(
            f"/web/tests?headless&loglevel=2&preset=desktop&timeout=15000&id={suite}",
            "",
            "",
            login="admin",
            timeout=120,
            success_signal="[HOOT] Test suite succeeded",
            error_checker=lambda message: "[HOOT]" not in message,
        )
