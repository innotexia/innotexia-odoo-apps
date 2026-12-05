import hashlib

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

ADDRESS_FIELDS = {"street", "street2", "zip", "city", "state_id", "country_id"}
MANAGER_GROUP = "innotexia_map_view.group_map_view_manager"
BUTTON_LIMIT = 20


class ResPartner(models.Model):
    _inherit = "res.partner"

    inx_geo_state = fields.Selection(
        [
            ("todo", "To locate"),
            ("done", "Located"),
            ("not_found", "Address not found"),
            ("error", "Error"),
        ],
        string="Geolocation status",
        copy=False,
        index=True,
    )
    inx_geo_hash = fields.Char(string="Geolocated address fingerprint", copy=False)

    # ------------------------------------------------------------------
    # Address helpers
    # ------------------------------------------------------------------
    def _inx_address_hash(self):
        self.ensure_one()
        parts = [
            self.street or "", self.street2 or "", self.zip or "", self.city or "",
            self.state_id.name or "", self.country_id.code or "",
        ]
        return hashlib.sha1("|".join(parts).strip().lower().encode()).hexdigest()

    def _inx_has_address(self):
        self.ensure_one()
        return bool(self.city or self.zip)

    def _inx_mark_todo(self, force=False):
        """Queue partners whose address changed (or all of them with force=True)."""
        todo = self.filtered(
            lambda p: p._inx_has_address()
            and (force or p.inx_geo_hash != p._inx_address_hash())
        )
        if todo:
            todo.write({"inx_geo_state": "todo"})

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        for partner, vals in zip(partners, vals_list):
            if vals.get("partner_latitude") or vals.get("partner_longitude"):
                partner.write({"inx_geo_state": "done", "inx_geo_hash": partner._inx_address_hash()})
            else:
                partner._inx_mark_todo()
        return partners

    def write(self, vals):
        res = super().write(vals)
        if ADDRESS_FIELDS & set(vals) and not {"partner_latitude", "partner_longitude"} & set(vals):
            self._inx_mark_todo()
        return res

    # ------------------------------------------------------------------
    # Geocoding
    # ------------------------------------------------------------------
    def _inx_geocode(self):
        geocoder = self.env["innotexia.geocoder"]
        has_date = "date_localization" in self._fields  # base_geolocalize compatibility
        for partner in self:
            if not partner._inx_has_address():
                continue
            result = geocoder._geocode(
                street=partner.street,
                zip_code=partner.zip,
                city=partner.city,
                state=partner.state_id.name,
                country=partner.country_id.name,
            )
            address_hash = partner._inx_address_hash()
            if result is None:
                partner.write({"inx_geo_state": "error"})
            elif result is False:
                partner.write({"inx_geo_state": "not_found", "inx_geo_hash": address_hash})
            else:
                vals = {
                    "partner_latitude": result[0],
                    "partner_longitude": result[1],
                    "inx_geo_state": "done",
                    "inx_geo_hash": address_hash,
                }
                if has_date:
                    vals["date_localization"] = fields.Date.context_today(partner)
                partner.write(vals)

    def action_inx_geocode(self):
        if not self.env.user.has_group(MANAGER_GROUP):
            raise AccessError(_("Only Map View managers can geocode addresses."))
        partners = self[:BUTTON_LIMIT]
        partners._inx_geocode()
        located = partners.filtered(lambda p: p.inx_geo_state == "done")
        if located:
            message, kind = _("%s address(es) located.", len(located)), "success"
        else:
            message, kind = _("The address could not be located."), "warning"
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "message": message,
                "type": kind,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    @api.model
    def _cron_inx_geocode(self):
        icp = self.env["ir.config_parameter"].sudo()
        if not icp.get_param("innotexia_map_view.auto_geocode"):
            return
        batch = int(icp.get_param("innotexia_map_view.batch_size") or 50)
        self.search([("inx_geo_state", "=", "todo")], limit=max(1, min(batch, 500)))._inx_geocode()
