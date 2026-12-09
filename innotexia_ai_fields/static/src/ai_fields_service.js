/** @odoo-module **/

import { reactive } from "@odoo/owl";
import { registry } from "@web/core/registry";

/**
 * Loads once per session the AI templates the current user may use,
 * so that form fields know whether to show the ✨ button.
 */
export const aiFieldsService = {
    dependencies: ["orm"],
    start(env, { orm }) {
        const state = reactive({ loaded: false, byModel: {} });
        let pending = null;

        function load() {
            if (!pending) {
                pending = orm.silent
                    .call("innotexia.ai.template", "innotexia_templates_for_user", [])
                    .then((templates) => {
                        const byModel = {};
                        for (const template of templates) {
                            (byModel[template.model_name] ||= []).push(template);
                        }
                        Object.assign(state, { loaded: true, byModel });
                    })
                    .catch(() => Object.assign(state, { loaded: true, byModel: {} }));
            }
            return pending;
        }

        return {
            state,
            load,
            templatesFor(model, fieldName) {
                if (!state.loaded) {
                    load();
                    return [];
                }
                return (state.byModel[model] || []).filter((t) => t.field_name === fieldName);
            },
        };
    },
};

registry.category("services").add("innotexia_ai_fields", aiFieldsService);
