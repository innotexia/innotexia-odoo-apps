/** @odoo-module **/

import { registry } from "@web/core/registry";

registry.category("web_tour.tours").add("innotexia_barcode_mobile_tour", {
    steps: () => [
        { trigger: ".o_ibm_tile_in", run: "click" },
        { trigger: ".o_ibm_card:contains(IBM-TOUR-1)", run: "click" },
        { trigger: ".o_ibm_line:contains(IBM Plain)" },
        { trigger: ".o_ibm_footer input", run: "edit IBM0001" },
        { trigger: ".o_ibm_footer input", run: "press Enter" },
        { trigger: ".o_ibm_message_success" },
        { trigger: ".o_ibm_line_complete:contains(IBM Plain)" },
        { trigger: ".o_ibm_validate:enabled", run: "click" },
        { trigger: ".o_ibm_message_success:contains(validated)" },
        { trigger: ".o_ibm_header button[aria-label='Home']", run: "click" },
        { trigger: ".o_ibm_tile_look", run: "click" },
        { trigger: ".o_ibm_footer input", run: "edit IBM0001" },
        { trigger: ".o_ibm_footer input", run: "press Enter" },
        { trigger: ".o_ibm_img" },
    ],
});
