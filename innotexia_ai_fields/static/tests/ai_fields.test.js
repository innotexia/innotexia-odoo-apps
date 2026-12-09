import { describe, expect, test } from "@odoo/hoot";
import { animationFrame } from "@odoo/hoot-mock";
import {
    contains,
    defineModels,
    fields,
    models,
    mountView,
    onRpc,
} from "@web/../tests/web_test_helpers";

describe.current.tags("desktop");

class InxProduct extends models.Model {
    _name = "inx.product";
    name = fields.Char();
    description = fields.Text();
    _records = [{ id: 1, name: "Chair", description: "Old text" }];
}
defineModels([InxProduct]);

const ARCH = `<form><sheet><field name="name"/><field name="description"/></sheet></form>`;

function mockTemplates() {
    onRpc("innotexia.ai.template", "innotexia_templates_for_user", () => [
        { id: 7, name: "Description", model_name: "inx.product", field_name: "description",
          output_format: "text", provider_label: "Demo" },
    ]);
}

test("the ✨ button only appears on configured fields", async () => {
    mockTemplates();
    await mountView({ type: "form", resModel: "inx.product", resId: 1, arch: ARCH });
    await animationFrame();
    expect(".o_field_widget[name=description] .o_inx_ai_button").toHaveCount(1);
    expect(".o_field_widget[name=name] .o_inx_ai_button").toHaveCount(0);
});

test("no button on readonly fields", async () => {
    mockTemplates();
    await mountView({
        type: "form", resModel: "inx.product", resId: 1,
        arch: `<form><field name="description" readonly="1"/></form>`,
    });
    await animationFrame();
    expect(".o_inx_ai_button").toHaveCount(0);
});

test("generate then replace the field value", async () => {
    mockTemplates();
    onRpc("innotexia.ai.template", "innotexia_generate", ({ args, kwargs }) => {
        expect.step(`generate:${args[0]}:${args[1]}:${kwargs.extra_instructions}`);
        return { ok: true, value: "A comfortable chair.", log_id: 1 };
    });
    await mountView({ type: "form", resModel: "inx.product", resId: 1, arch: ARCH });
    await contains(".o_field_widget[name=description] .o_inx_ai_button").click();
    await contains(".o_inx_ai_extra").edit("short");
    await contains(".o_inx_ai_generate").click();
    expect(".o_inx_ai_result").toHaveText("A comfortable chair.");
    await contains(".o_inx_ai_replace").click();
    expect(".o_field_widget[name=description] textarea").toHaveValue("A comfortable chair.");
    expect.verifySteps(["generate:7:1:short"]);
});

test("provider errors are shown in the dialog", async () => {
    mockTemplates();
    onRpc("innotexia.ai.template", "innotexia_generate", () => ({ ok: false, error: "Invalid key" }));
    await mountView({ type: "form", resModel: "inx.product", resId: 1, arch: ARCH });
    await contains(".o_field_widget[name=description] .o_inx_ai_button").click();
    await contains(".o_inx_ai_generate").click();
    expect(".o_inx_ai_error").toHaveText("Invalid key");
    expect(".o_inx_ai_replace").toHaveCount(0);
});

test("unsaved changes are saved before generating", async () => {
    mockTemplates();
    onRpc("inx.product", "web_save", () => {
        expect.step("save");
    });
    onRpc("innotexia.ai.template", "innotexia_generate", () => {
        expect.step("generate");
        return { ok: true, value: "New text", log_id: 1 };
    });
    await mountView({ type: "form", resModel: "inx.product", resId: 1, arch: ARCH });
    await contains(".o_field_widget[name=name] input").edit("Armchair");
    await contains(".o_field_widget[name=description] .o_inx_ai_button").click();
    await contains(".o_inx_ai_generate").click();
    expect.verifySteps(["save", "generate"]);
});
