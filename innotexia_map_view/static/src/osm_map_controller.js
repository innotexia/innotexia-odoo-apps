import { Component, useRef } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { useBus, useService } from "@web/core/utils/hooks";
import { useModel } from "@web/model/model";
import { CogMenu } from "@web/search/cog_menu/cog_menu";
import { Layout } from "@web/search/layout";
import { SearchBar } from "@web/search/search_bar/search_bar";
import { useSearchBarToggler } from "@web/search/search_bar/search_bar_toggler";
import { ActionHelper } from "@web/views/action_helper";
import { standardViewProps } from "@web/views/standard_view_props";

export class OsmMapController extends Component {
    static template = "innotexia_map_view.OsmMapView";
    static components = { ActionHelper, Layout, CogMenu, SearchBar };
    static props = {
        ...standardViewProps,
        Model: Function,
        Renderer: Function,
        archInfo: Object,
    };

    setup() {
        this.rootRef = useRef("root");
        this.notification = useService("notification");
        this.model = useModel(this.props.Model, {
            resModel: this.props.resModel,
            archInfo: this.props.archInfo,
        });
        useBus(this.model.bus, "update", () => this.render(true));
        this.searchBarToggler = useSearchBarToggler();
        this.state = { geocoding: false };
    }

    get data() {
        return this.model.data;
    }

    get displayNoContent() {
        return this.data.total === 0;
    }

    get missingMessage() {
        return _t("%s record(s) have no location yet.", this.data.missing);
    }

    get truncatedMessage() {
        return _t("Showing the first %(shown)s of %(total)s records. Refine your search to see the others.", {
            shown: this.data.shown,
            total: this.data.total,
        });
    }

    openRecord(resId) {
        const activeIds = this.data.points.map((p) => p.id);
        this.props.selectRecord(resId, { activeIds });
    }

    async onGeocode() {
        if (this.state.geocoding) {
            return;
        }
        this.state.geocoding = true;
        this.render();
        try {
            const res = await this.model.geocode();
            const parts = [_t("%s located", res.located)];
            if (res.failed) {
                parts.push(_t("%s not found", res.failed));
            }
            if (res.queued) {
                parts.push(_t("%s queued for the scheduled action", res.queued));
            }
            this.notification.add(parts.join(" · "), { type: res.located ? "success" : "warning" });
        } finally {
            this.state.geocoding = false;
            this.render();
        }
    }
}
