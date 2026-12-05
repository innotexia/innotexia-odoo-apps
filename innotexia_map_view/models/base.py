from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
DEFAULT_ATTRIBUTION = (
    '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">'
    "OpenStreetMap</a> contributors"
)
MAX_LIMIT = 5000
GEOCODE_NOW = 10  # records geocoded synchronously from the map banner (1 request/second)
MANAGER_GROUP = "innotexia_map_view.group_map_view_manager"


class Base(models.AbstractModel):
    _inherit = "base"

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @api.model
    def _inx_map_partner_of(self, records, res_partner):
        """Return a list of (record, partner_or_None) pairs."""
        if res_partner:
            return [(rec, rec[res_partner]) for rec in records]
        if self._name == "res.partner":
            return [(rec, rec) for rec in records]
        return [(rec, None) for rec in records]

    @api.model
    def _inx_map_check_args(self, latitude, longitude, res_partner):
        if res_partner:
            field = self._fields.get(res_partner)
            if not field or field.type != "many2one" or field.comodel_name != "res.partner":
                raise UserError(_("'%s' is not a many2one field to res.partner.", res_partner))
        else:
            for fname in (latitude, longitude):
                if not fname or fname not in self._fields:
                    raise UserError(_("Unknown coordinate field '%s'.", fname))

    # ------------------------------------------------------------------
    # RPC used by the osm_map view
    # ------------------------------------------------------------------
    @api.model
    def innotexia_map_points(self, domain=None, latitude=None, longitude=None,
                             res_partner=None, fields=None, limit=1000):
        """Return the points to display for ``domain`` (access rights apply)."""
        self._inx_map_check_args(latitude, longitude, res_partner)
        limit = max(1, min(int(limit or 1000), MAX_LIMIT))
        fnames = [f for f in (fields or []) if f in self._fields]
        labels = self.fields_get(fnames, ["string"]) if fnames else {}

        records = self.search(domain or [], limit=limit)
        total = len(records) if len(records) < limit else self.search_count(domain or [])
        points, missing = [], 0
        for rec, partner in self._inx_map_partner_of(records, res_partner):
            if res_partner:
                lat = partner.partner_latitude if partner else 0.0
                lng = partner.partner_longitude if partner else 0.0
            else:
                lat, lng = rec[latitude], rec[longitude]
            if not lat and not lng:
                missing += 1
                continue
            values = []
            for fname in fnames:
                text = rec._fields[fname].convert_to_display_name(rec[fname], rec)
                if text:
                    values.append({"label": labels[fname]["string"], "value": str(text)})
            points.append({
                "id": rec.id,
                "name": rec.display_name,
                "lat": lat,
                "lng": lng,
                "values": values,
            })

        icp = self.env["ir.config_parameter"].sudo()
        geocodable = bool(res_partner) or self._name == "res.partner"
        return {
            "points": points,
            "total": total,
            "shown": len(records),
            "missing": missing,
            "can_geocode": geocodable and self.env.user.has_group(MANAGER_GROUP),
            "tiles": {
                "url": icp.get_param("innotexia_map_view.tile_url") or DEFAULT_TILE_URL,
                "attribution": icp.get_param("innotexia_map_view.tile_attribution")
                or DEFAULT_ATTRIBUTION,
            },
        }

    @api.model
    def innotexia_map_geocode(self, domain=None, res_partner=None, limit=1000):
        """Geocode partners without coordinates behind ``domain``.

        The first GEOCODE_NOW are geocoded now; the others are queued for the cron.
        """
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(_("Only Map View managers can geocode addresses."))
        if not res_partner and self._name != "res.partner":
            raise UserError(_("This map is not based on contacts: nothing to geocode."))
        if res_partner:
            self._inx_map_check_args(None, None, res_partner)
        records = self.search(domain or [], limit=limit)
        partners = self.env["res.partner"]
        for _rec, partner in self._inx_map_partner_of(records, res_partner):
            if partner and not partner.partner_latitude and not partner.partner_longitude:
                partners |= partner
        partners = partners.filtered(lambda p: p._inx_has_address())
        now, later = partners[:GEOCODE_NOW], partners[GEOCODE_NOW:]
        later._inx_mark_todo(force=True)
        now._inx_geocode()
        return {
            "located": len(now.filtered(lambda p: p.inx_geo_state == "done")),
            "failed": len(now.filtered(lambda p: p.inx_geo_state != "done")),
            "queued": len(later),
        }
