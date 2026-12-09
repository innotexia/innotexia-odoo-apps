import logging
import threading
import time

import requests

from odoo import api, models

_logger = logging.getLogger(__name__)

DEFAULT_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
MIN_INTERVAL = 1.0  # seconds between two requests (Nominatim usage policy: max 1 request/second)
TIMEOUT = 10

_lock = threading.Lock()
_last_call = [0.0]


class InnotexiaGeocoder(models.AbstractModel):
    _name = "innotexia.geocoder"
    _description = "Map View Geocoder (Nominatim)"

    @api.model
    def _user_agent(self):
        icp = self.env["ir.config_parameter"].sudo()
        email = icp.get_param("innotexia_map_view.contact_email") or ""
        agent = "InnotexiaMapView/1.0 (+https://innotexia.com/support)"
        return agent + (" contact: %s" % email if email else "")

    @api.model
    def _request(self, params):
        """One rate-limited call. Returns the decoded JSON list or None on error."""
        icp = self.env["ir.config_parameter"].sudo()
        url = icp.get_param("innotexia_map_view.nominatim_url") or DEFAULT_NOMINATIM_URL
        headers = {"User-Agent": self._user_agent(), "Accept-Language": "en"}
        params = dict(params, format="jsonv2", limit=1)
        with _lock:
            wait = MIN_INTERVAL - (time.monotonic() - _last_call[0])
            if wait > 0:
                time.sleep(wait)
            try:
                response = requests.get(url, params=params, headers=headers, timeout=TIMEOUT)
                response.raise_for_status()
                return response.json()
            except (requests.RequestException, ValueError) as error:
                _logger.warning("Geocoding request failed: %s", error)
                return None
            finally:
                _last_call[0] = time.monotonic()

    @api.model
    def _geocode(self, street=None, zip_code=None, city=None, state=None, country=None):
        """Geocode an address.

        :return: (lat, lng) when found, False when not found, None on error.
        """
        base = {k: v for k, v in {
            "postalcode": zip_code, "city": city, "state": state, "country": country,
        }.items() if v}
        if not base.get("city") and not base.get("postalcode"):
            return False
        attempts = [dict(base, street=street)] if street else []
        attempts.append(base)
        for params in attempts:
            data = self._request(params)
            if data is None:
                return None
            if data:
                try:
                    return float(data[0]["lat"]), float(data[0]["lon"])
                except (KeyError, TypeError, ValueError):
                    return None
        return False
