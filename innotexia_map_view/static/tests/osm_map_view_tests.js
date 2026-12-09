/** @odoo-module **/

import { click, getFixture, nextTick } from "@web/../tests/helpers/utils";
import { makeView, setupViewRegistries } from "@web/../tests/views/helpers";

let serverData, target;

// The 17.0 test setup mocks every asset under /static/lib/ (loadJS resolves without loading),
// so Leaflet is injected here with real <script>/<link> tags.
const LIB = "/innotexia_map_view/static/lib";
function injectOnce(tag, attrs) {
    const key = attrs.src || attrs.href;
    if (document.head.querySelector(`[data-inx-lib="${key}"]`)) {
        return Promise.resolve();
    }
    return new Promise((resolve, reject) => {
        const el = Object.assign(document.createElement(tag), attrs);
        el.dataset.inxLib = key;
        el.onload = resolve;
        el.onerror = reject;
        document.head.appendChild(el);
    });
}
async function loadLeafletForTests() {
    await injectOnce("link", { rel: "stylesheet", href: `${LIB}/leaflet/leaflet.css` });
    await injectOnce("link", { rel: "stylesheet", href: `${LIB}/leaflet.markercluster/MarkerCluster.css` });
    await injectOnce("script", { src: `${LIB}/leaflet/leaflet.js` });
    await injectOnce("script", { src: `${LIB}/leaflet.markercluster/leaflet.markercluster.js` });
}

async function waitFor(selector, timeout = 3000) {
    const start = Date.now();
    while (!target.querySelector(selector)) {
        if (Date.now() - start > timeout) {
            throw new Error(`timeout waiting for ${selector}`);
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
    }
    await nextTick();
    return target.querySelector(selector);
}

function pointsResponse(canGeocode = false) {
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
}

QUnit.module("innotexia_map_view", (hooks) => {
    hooks.before(loadLeafletForTests);
    hooks.beforeEach(() => {
        target = getFixture();
        serverData = {
            models: {
                "inx.shop": {
                    fields: {
                        name: { string: "Name", type: "char" },
                        lat: { string: "Latitude", type: "float" },
                        lng: { string: "Longitude", type: "float" },
                    },
                    records: [
                        { id: 1, name: "Harbour shop", lat: 48.85, lng: 2.35 },
                        { id: 2, name: "Hill shop", lat: 45.76, lng: 4.83 },
                        { id: 3, name: "Nowhere shop", lat: 0, lng: 0 },
                    ],
                },
            },
        };
        setupViewRegistries();
    });

    QUnit.test("renders markers and the missing-location banner", async (assert) => {
        await makeView({
            type: "osm_map",
            resModel: "inx.shop",
            serverData,
            arch: `<osm_map latitude="lat" longitude="lng"><field name="name"/></osm_map>`,
            mockRPC(route, args) {
                if (args.method === "innotexia_map_points") {
                    assert.step(`points:${args.kwargs.latitude},${args.kwargs.longitude}`);
                    return pointsResponse();
                }
            },
        });
        await waitFor(".o_inx_map_marker, .marker-cluster");
        assert.verifySteps(["points:lat,lng"]);
        assert.containsOnce(target, ".o_inx_map_view");
        assert.strictEqual(
            target.querySelector(".o_inx_map_missing").textContent,
            "1 record(s) have no location yet."
        );
        assert.containsNone(target, ".o_inx_map_geocode");
    });

    QUnit.test("popup opens the record", async (assert) => {
        await makeView({
            type: "osm_map",
            resModel: "inx.shop",
            serverData,
            arch: `<osm_map latitude="lat" longitude="lng"><field name="name"/></osm_map>`,
            selectRecord: (resId) => assert.step(`open:${resId}`),
            mockRPC(route, args) {
                if (args.method === "innotexia_map_points") {
                    return pointsResponse();
                }
            },
        });
        await waitFor(".o_inx_map_marker, .marker-cluster");
        if (!target.querySelector(".o_inx_map_marker[title='Harbour shop']")) {
            await click(target, ".marker-cluster");
            await waitFor(".o_inx_map_marker[title='Harbour shop']");
        }
        await click(target, ".o_inx_map_marker[title='Harbour shop']");
        await waitFor(".o_inx_map_open");
        assert.strictEqual(target.querySelector(".o_inx_map_popup_title").textContent, "Harbour shop");
        await click(target, ".o_inx_map_open");
        assert.verifySteps(["open:1"]);
    });

    QUnit.test("managers see the 'Locate now' button", async (assert) => {
        await makeView({
            type: "osm_map",
            resModel: "inx.shop",
            serverData,
            arch: `<osm_map latitude="lat" longitude="lng"/>`,
            mockRPC(route, args) {
                if (args.method === "innotexia_map_points") {
                    return pointsResponse(true);
                }
            },
        });
        await waitFor(".o_inx_map_geocode");
        assert.containsOnce(target, ".o_inx_map_geocode");
    });
});
