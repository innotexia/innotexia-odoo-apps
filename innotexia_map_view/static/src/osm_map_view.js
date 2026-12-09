/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { OsmMapArchParser } from "./osm_map_arch_parser";
import { OsmMapController } from "./osm_map_controller";
import { OsmMapModel } from "./osm_map_model";
import { OsmMapRenderer } from "./osm_map_renderer";

export const osmMapView = {
    type: "osm_map",
    display_name: _t("Map"),
    icon: "fa fa-map-marker",
    multiRecord: true,
    searchMenuTypes: ["filter", "favorite"],
    ArchParser: OsmMapArchParser,
    Controller: OsmMapController,
    Model: OsmMapModel,
    Renderer: OsmMapRenderer,

    props: (genericProps, view) => {
        const { ArchParser, Model, Renderer } = view;
        return {
            ...genericProps,
            archInfo: new ArchParser().parse(genericProps.arch),
            Model,
            Renderer,
        };
    },
};

registry.category("views").add("osm_map", osmMapView);
