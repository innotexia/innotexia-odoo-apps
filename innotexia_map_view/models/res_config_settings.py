from odoo import fields, models

from .base import DEFAULT_ATTRIBUTION, DEFAULT_TILE_URL
from .geocoder import DEFAULT_NOMINATIM_URL


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    inx_map_tile_url = fields.Char(
        string="Tile server URL",
        config_parameter="innotexia_map_view.tile_url",
        default=DEFAULT_TILE_URL,
    )
    inx_map_tile_attribution = fields.Char(
        string="Map attribution",
        config_parameter="innotexia_map_view.tile_attribution",
        default=DEFAULT_ATTRIBUTION,
    )
    inx_map_nominatim_url = fields.Char(
        string="Geocoding service URL",
        config_parameter="innotexia_map_view.nominatim_url",
        default=DEFAULT_NOMINATIM_URL,
    )
    inx_map_contact_email = fields.Char(
        string="Contact e-mail for the geocoding service",
        config_parameter="innotexia_map_view.contact_email",
    )
    inx_map_auto_geocode = fields.Boolean(
        string="Locate new addresses automatically",
        config_parameter="innotexia_map_view.auto_geocode",
    )
    inx_map_batch_size = fields.Integer(
        string="Addresses per run",
        config_parameter="innotexia_map_view.batch_size",
        default=50,
    )

    def set_values(self):
        super().set_values()
        cron = self.env.ref("innotexia_map_view.ir_cron_inx_geocode", raise_if_not_found=False)
        if cron and cron.sudo().active != self.inx_map_auto_geocode:
            cron.sudo().active = self.inx_map_auto_geocode

