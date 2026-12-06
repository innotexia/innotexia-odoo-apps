from lxml import etree

from odoo import _, fields, models

OSM_MAP_ATTRIBUTES = {
    "__validate__",  # ir.ui.view implementation detail
    "string",
    "class",
    "js_class",
    "create",
    "edit",
    "delete",
    "latitude",
    "longitude",
    "res_partner",
    "limit",
}
COORDINATE_TYPES = ("float", "monetary")


class IrUiView(models.Model):
    _inherit = "ir.ui.view"

    type = fields.Selection(selection_add=[("osm_map", "Map")])

    def _get_view_info(self):
        return {"osm_map": {"icon": "fa fa-map-marker"}} | super()._get_view_info()

    def _postprocess_tag_osm_map(self, node, name_manager, node_info):
        for attr in ("latitude", "longitude", "res_partner"):
            fname = node.get(attr)
            if fname:
                name_manager.has_field(node, fname, node_info)

    def _validate_tag_osm_map(self, node, name_manager, node_info):
        if not node_info["validate"]:
            return
        for child in node.iterchildren(tag=etree.Element):
            if child.tag != "field":
                self._raise_view_error(
                    _("Map view children can only be <field> elements, got <%s>.", child.tag), child
                )
        unknown = set(node.attrib) - OSM_MAP_ATTRIBUTES
        if unknown:
            self._raise_view_error(
                _("Invalid attributes in map view: %s", ", ".join(sorted(unknown))), node
            )
        model = name_manager.model
        lat, lng, partner = node.get("latitude"), node.get("longitude"), node.get("res_partner")
        if partner:
            if lat or lng:
                self._raise_view_error(
                    _("Map view: use either 'res_partner' or 'latitude'/'longitude', not both."), node
                )
            field = model._fields.get(partner)
            if (
                not field or field.type != "many2one" or field.comodel_name != "res.partner"
            ):
                self._raise_view_error(
                    _("Map view: '%s' must be a many2one field to res.partner.", partner), node
                )
        elif lat and lng:
            for fname in (lat, lng):
                field = model._fields.get(fname)
                if not field or field.type not in COORDINATE_TYPES:
                    self._raise_view_error(
                        _("Map view: '%s' must be a float field.", fname), node
                    )
        else:
            self._raise_view_error(
                _("Map view needs either a 'res_partner' attribute or both 'latitude' and 'longitude'."),
                node,
            )
        limit = node.get("limit")
        if limit and (not limit.isdigit() or int(limit) <= 0):
            self._raise_view_error(_("Map view: 'limit' must be a positive integer."), node)
