/** @odoo-module **/

import { registry } from "@web/core/registry";
import { click, editInput, getFixture, nextTick } from "@web/../tests/helpers/utils";
import { makeView, setupViewRegistries } from "@web/../tests/views/helpers";
import { aiFieldsService } from "@innotexia_ai_fields/ai_fields_service";

let serverData, target;

const ARCH = `<form><sheet><field name="name"/><field name="description"/></sheet></form>`;
const TEMPLATES = [
    { id: 7, name: "Description", model_name: "inx.product", field_name: "description",
      output_format: "text", provider_label: "Demo" },
];

async function settle() {
    for (let i = 0; i < 5; i++) {
        await nextTick();
    }
}

QUnit.module("innotexia_ai_fields", (hooks) => {
    hooks.beforeEach(() => {
        target = getFixture();
        serverData = {
            models: {
                "inx.product": {
                    fields: {
                        name: { string: "Name", type: "char" },
                        description: { string: "Description", type: "text" },
                    },
                    records: [{ id: 1, name: "Chair", description: "Old text" }],
                },
            },
        };
        setupViewRegistries();
        registry.category("services").add("innotexia_ai_fields", aiFieldsService, { force: true });
    });

    function mockRPC(extra = {}) {
        return (route, args) => {
            if (args.method === "innotexia_templates_for_user") {
                return TEMPLATES;
            }
            if (args.method in extra) {
                return extra[args.method](args);
            }
        };
    }

    QUnit.test("the button only appears on configured fields", async (assert) => {
        await makeView({ type: "form", resModel: "inx.product", resId: 1, serverData, arch: ARCH, mockRPC: mockRPC() });
        await settle();
        assert.containsOnce(target, ".o_field_widget[name=description] .o_inx_ai_button");
        assert.containsNone(target, ".o_field_widget[name=name] .o_inx_ai_button");
    });

    QUnit.test("no button on readonly fields", async (assert) => {
        await makeView({
            type: "form", resModel: "inx.product", resId: 1, serverData, mockRPC: mockRPC(),
            arch: `<form><field name="description" readonly="1"/></form>`,
        });
        await settle();
        assert.containsNone(target, ".o_inx_ai_button");
    });

    QUnit.test("generate then replace the field value", async (assert) => {
        await makeView({
            type: "form", resModel: "inx.product", resId: 1, serverData, arch: ARCH,
            mockRPC: mockRPC({
                innotexia_generate: (args) => {
                    assert.step(`generate:${args.args[0]}:${args.args[1]}:${args.kwargs.extra_instructions}`);
                    return { ok: true, value: "A comfortable chair.", log_id: 1 };
                },
            }),
        });
        await settle();
        await click(target, ".o_field_widget[name=description] .o_inx_ai_button");
        await editInput(document.body, ".o_inx_ai_extra", "short");
        await click(document.body, ".o_inx_ai_generate");
        await settle();
        assert.strictEqual(document.body.querySelector(".o_inx_ai_result").textContent.trim(), "A comfortable chair.");
        await click(document.body, ".o_inx_ai_replace");
        await settle();
        assert.strictEqual(target.querySelector(".o_field_widget[name=description] textarea").value, "A comfortable chair.");
        assert.verifySteps(["generate:7:1:short"]);
    });

    QUnit.test("provider errors are shown in the dialog", async (assert) => {
        await makeView({
            type: "form", resModel: "inx.product", resId: 1, serverData, arch: ARCH,
            mockRPC: mockRPC({ innotexia_generate: () => ({ ok: false, error: "Invalid key" }) }),
        });
        await settle();
        await click(target, ".o_field_widget[name=description] .o_inx_ai_button");
        await click(document.body, ".o_inx_ai_generate");
        await settle();
        assert.strictEqual(document.body.querySelector(".o_inx_ai_error").textContent.trim(), "Invalid key");
        assert.containsNone(document.body, ".o_inx_ai_replace");
    });

    QUnit.test("unsaved changes are saved before generating", async (assert) => {
        await makeView({
            type: "form", resModel: "inx.product", resId: 1, serverData, arch: ARCH,
            mockRPC: mockRPC({
                web_save: () => {
                    assert.step("save");
                },
                innotexia_generate: () => {
                    assert.step("generate");
                    return { ok: true, value: "New text", log_id: 1 };
                },
            }),
        });
        await settle();
        await editInput(target, ".o_field_widget[name=name] input", "Armchair");
        await click(target, ".o_field_widget[name=description] .o_inx_ai_button");
        await click(document.body, ".o_inx_ai_generate");
        await settle();
        assert.verifySteps(["save", "generate"]);
    });
});
