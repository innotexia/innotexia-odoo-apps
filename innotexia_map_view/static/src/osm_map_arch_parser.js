/** @odoo-module **/

import { getActiveActions } from "@web/views/utils";

export class OsmMapArchParser {
    parse(xmlDoc) {
        const limit = parseInt(xmlDoc.getAttribute("limit") || "1000", 10);
        const fieldNames = [];
        for (const child of xmlDoc.children) {
            if (child.tagName === "field") {
                fieldNames.push(child.getAttribute("name"));
            }
        }
        return {
            activeActions: getActiveActions(xmlDoc),
            latitude: xmlDoc.getAttribute("latitude") || null,
            longitude: xmlDoc.getAttribute("longitude") || null,
            resPartner: xmlDoc.getAttribute("res_partner") || null,
            limit: Number.isFinite(limit) && limit > 0 ? limit : 1000,
            fieldNames,
        };
    }
}
