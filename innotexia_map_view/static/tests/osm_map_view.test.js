import { describe, expect, test } from "@odoo/hoot";
import { click, queryAll, waitFor } from "@odoo/hoot-dom";
import { animationFrame } from "@odoo/hoot-mock";
import {
    defineModels,
    fields,
    models,
    mountView,
    onRpc,
} from "@web/../tests/web_test_helpers";
import { defineMailModels } from "@mail/../tests/mail_test_helpers";
import "@innotexia_map_view/osm_map_view";

describe.current.tags("desktop");

class Shop extends models.Model {
    _name = "inx.shop";
    name = fields.Char();
    lat = fields.Float();
    lng = fields.Float();
    _records = [
        { id: 1, name: "Harbour shop", lat: 48.85, lng: 2.35 },
        { id: 2, name: "Hill shop", lat: 45.76, lng: 4.83 },
        { id: 3, name: "Nowhere shop", lat: 0, lng: 0 },
    ];
    _views = {
        osm_map: `<osm_map latitude="lat" longitude="lng"><field name="name"/></osm_map>`,
    };
}
defineMailModels();
defineModels([Shop]);

function mockPoints({ canGeocode = false } = {}) {
    onRpc("inx.shop", "innotexia_map_points", ({ kwargs }) => {
        expect.step(`points:${kwargs.latitude},${kwargs.longitude}`);
        return {
            points: [
                { id: 1, name: "Harbour shop", lat: 48.85, lng: 2.35, values: [{ label: "Name", value: "Harbour shop" }] },
                { id: 2, name: "Hill shop", lat: 45.76, lng: 4.83, values: [] },
            ],
            total: 3,
            shown: 3,
            missing: 1,
            can_geocode: canGeocode,
            tiles: { url: "", attribution: "" },
        };
    });
}

test("renders a marker per located record and a missing-location banner", async () => {
    mockPoints();
    await mountView({ type: "osm_map", resModel: "inx.shop" });
    await waitFor(".o_inx_map_marker, .marker-cluster", { timeout: 3000 });
    expect.verifySteps(["points:lat,lng"]);
    expect(".o_inx_map_view").toHaveCount(1);
    expect(".o_inx_map_missing").toHaveText("1 record(s) have no location yet.");
    expect(".o_inx_map_geocode").toHaveCount(0);
});

test("popup opens the record", async () => {
    mockPoints();
    await mountView({
        type: "osm_map",
        resModel: "inx.shop",
        selectRecord: (resId) => expect.step(`open:${resId}`),
    });
    await waitFor(".o_inx_map_marker, .marker-cluster", { timeout: 3000 });
    await animationFrame();
    if (!queryAll(".o_inx_map_marker[title='Harbour shop']").length) {
        await click(".marker-cluster"); // clustered at this zoom: zoom in
        await waitFor(".o_inx_map_marker[title='Harbour shop']", { timeout: 3000 });
    }
    await click(".o_inx_map_marker[title='Harbour shop']");
    await waitFor(".o_inx_map_open", { timeout: 3000 });
    expect(".o_inx_map_popup_title").toHaveText("Harbour shop");
    await click(".o_inx_map_open");
    expect.verifySteps(["points:lat,lng", "open:1"]);
});

test("managers see the 'Locate now' button", async () => {
    mockPoints({ canGeocode: true });
    await mountView({ type: "osm_map", resModel: "inx.shop" });
    await waitFor(".o_inx_map_geocode", { timeout: 3000 });
    expect.verifySteps(["points:lat,lng"]);
    expect(".o_inx_map_geocode").toHaveCount(1);
});
