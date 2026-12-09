/** @odoo-module **/

import { Model } from "@web/model/model";

export class OsmMapModel extends Model {
    setup(params) {
        this.resModel = params.resModel;
        this.archInfo = params.archInfo;
        this.searchParams = { domain: [], context: {} };
        this.data = { points: [], total: 0, shown: 0, missing: 0, can_geocode: false, tiles: null };
    }

    async load(searchParams) {
        this.searchParams = { domain: searchParams.domain, context: searchParams.context };
        const { latitude, longitude, resPartner, fieldNames, limit } = this.archInfo;
        this.data = await this.orm.call(this.resModel, "innotexia_map_points", [], {
            domain: searchParams.domain || [],
            latitude,
            longitude,
            res_partner: resPartner,
            fields: fieldNames,
            limit,
            context: searchParams.context,
        });
    }

    async reload() {
        await this.load(this.searchParams);
        this.notify();
    }

    async geocode() {
        const result = await this.orm.call(this.resModel, "innotexia_map_geocode", [], {
            domain: this.searchParams.domain || [],
            res_partner: this.archInfo.resPartner,
            context: this.searchParams.context,
        });
        await this.reload();
        return result;
    }

    hasData() {
        return this.data.total > 0;
    }
}
