/** @odoo-module **/

import { registry } from "@web/core/registry";

function scan(code) {
    return {
        trigger: ".o_ibm_footer input",
        run() {
            const input = document.querySelector(".o_ibm_footer input");
            input.value = code;
            input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
        },
    };
}

registry.category("web_tour.tours").add("innotexia_barcode_mobile_tour", {
    test: true,
    steps: () => [
        { trigger: ".o_ibm_tile_in", run: "click" },
        { trigger: ".o_ibm_card:contains(IBM-TOUR-1)", run: "click" },
        { trigger: ".o_ibm_line:contains(IBM Plain)", isCheck: true },
        scan("IBM0001"),
        { trigger: ".o_ibm_message_success", isCheck: true },
        { trigger: ".o_ibm_line_complete:contains(IBM Plain)", isCheck: true },
        { trigger: ".o_ibm_validate:enabled", run: "click" },
        { trigger: ".o_ibm_message_success:contains(validated)", isCheck: true },
        { trigger: ".o_ibm_header button[aria-label='Home']", run: "click" },
        { trigger: ".o_ibm_tile_look", run: "click" },
        scan("IBM0001"),
        { trigger: ".o_ibm_img", isCheck: true },
    ],
});
