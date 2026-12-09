import { Component, onWillStart, onWillUnmount, signal, t, useProps } from "@odoo/owl";
import { loadCSS, loadJS } from "@web/core/assets";
import { _t } from "@web/core/l10n/translation";
import { useLayoutEffect } from "@web/owl2/utils";

const LIB = "/innotexia_map_view/static/lib";
const WORLD_VIEW = { center: [20, 0], zoom: 2 };

export async function loadLeaflet() {
    await Promise.all([
        loadCSS(`${LIB}/leaflet/leaflet.css`),
        loadCSS(`${LIB}/leaflet.markercluster/MarkerCluster.css`),
        loadCSS(`${LIB}/leaflet.markercluster/MarkerCluster.Default.css`),
    ]);
    await loadJS(`${LIB}/leaflet/leaflet.js`);
    await loadJS(`${LIB}/leaflet.markercluster/leaflet.markercluster.js`);
}

export class OsmMapRenderer extends Component {
    static template = "innotexia_map_view.OsmMapRenderer";

    props = useProps({
        data: t.object(),
        openRecord: t.function(),
    });

    mapRef = signal.ref();

    setup() {
        this.map = null;
        this.cluster = null;
        this.resizeObserver = null;
        onWillStart(loadLeaflet);
        useLayoutEffect(
            (data) => {
                this.ensureMap(data);
                this.renderMarkers(data);
            },
            () => [this.props.data]
        );
        onWillUnmount(() => {
            this.resizeObserver?.disconnect();
            if (this.map) {
                // A zoom animation may still be pending: Leaflet ends it from a timer that
                // survives map.remove() and would then crash. Mark it as finished first.
                this.map._animatingZoom = false;
                this.map.off();
                this.map.remove();
            }
            this.map = null;
        });
    }

    ensureMap(data) {
        if (this.map) {
            return;
        }
        const L = window.L;
        const el = this.mapRef();
        this.map = L.map(el, { worldCopyJump: true, minZoom: 1, maxZoom: 19 });
        this.map.setView(WORLD_VIEW.center, WORLD_VIEW.zoom);
        if (data.tiles?.url) {
            L.tileLayer(data.tiles.url, {
                attribution: data.tiles.attribution || "",
                maxZoom: 19,
            }).addTo(this.map);
        }
        this.cluster = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 50 });
        this.map.addLayer(this.cluster);
        this.resizeObserver = new ResizeObserver(() => this.map?.invalidateSize());
        this.resizeObserver.observe(el);
    }

    renderMarkers(data) {
        const L = window.L;
        this.cluster.clearLayers();
        const icon = L.divIcon({
            className: "o_inx_map_marker",
            html: '<span class="o_inx_map_pin"></span>',
            iconSize: [26, 34],
            iconAnchor: [13, 34],
            popupAnchor: [0, -30],
        });
        const markers = data.points.map((point) => {
            const marker = L.marker([point.lat, point.lng], { icon, title: point.name });
            marker.bindPopup(() => this.buildPopup(point), { minWidth: 200, maxWidth: 320 });
            return marker;
        });
        this.cluster.addLayers(markers);
        if (markers.length) {
            this.map.fitBounds(this.cluster.getBounds(), { padding: [40, 40], maxZoom: 15 });
        } else {
            this.map.setView(WORLD_VIEW.center, WORLD_VIEW.zoom);
        }
    }

    /** Built with DOM APIs (textContent) so record values are never interpreted as HTML. */
    buildPopup(point) {
        const root = document.createElement("div");
        root.className = "o_inx_map_popup";
        const title = document.createElement("div");
        title.className = "o_inx_map_popup_title fw-bold mb-1";
        title.textContent = point.name;
        root.appendChild(title);
        for (const { label, value } of point.values) {
            const row = document.createElement("div");
            row.className = "o_inx_map_popup_row small";
            const labelEl = document.createElement("span");
            labelEl.className = "text-muted me-1";
            labelEl.textContent = `${label}:`;
            const valueEl = document.createElement("span");
            valueEl.textContent = value;
            row.append(labelEl, valueEl);
            root.appendChild(row);
        }
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-primary btn-sm mt-2 o_inx_map_open";
        button.textContent = _t("Open");
        button.addEventListener("click", () => this.props.openRecord(point.id));
        root.appendChild(button);
        return root;
    }
}
