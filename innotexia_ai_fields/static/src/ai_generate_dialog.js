import { Component, markup, proxy, t, useProps } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { _t } from "@web/core/l10n/translation";
import { useService } from "@web/core/utils/hooks";

export class AiGenerateDialog extends Component {
    static template = "innotexia_ai_fields.AiGenerateDialog";
    static components = { Dialog };

    props = useProps({
        record: t.object(),
        fieldName: t.string(),
        fieldType: t.string(),
        templates: t.array(),
        close: t.function(),
    });

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = proxy({
            templateId: String(this.props.templates[0].id),
            extra: "",
            loading: false,
            value: null,
            error: null,
        });
    }

    get template() {
        return this.props.templates.find((tmpl) => tmpl.id === Number(this.state.templateId));
    }

    get isHtml() {
        return this.props.fieldType === "html";
    }

    get preview() {
        return this.isHtml ? markup(this.state.value || "") : this.state.value;
    }

    get hasCurrentValue() {
        const value = this.props.record.data[this.props.fieldName];
        return Boolean(value && String(value).trim() && String(value) !== "<p><br></p>");
    }

    async generate() {
        const record = this.props.record;
        this.state.error = null;
        this.state.loading = true;
        try {
            if (record.isNew || (await record.isDirty())) {
                const saved = await record.save();
                if (!saved || !record.resId) {
                    this.state.error = _t("Please fix the record so that it can be saved first.");
                    return;
                }
            }
            const result = await this.orm.call(
                "innotexia.ai.template",
                "innotexia_generate",
                [[this.template.id], record.resId],
                { extra_instructions: this.state.extra }
            );
            if (result.ok) {
                this.state.value = result.value;
            } else {
                this.state.error = result.error;
            }
        } catch (error) {
            this.state.error = error.data?.message || error.message || _t("Generation failed.");
        } finally {
            this.state.loading = false;
        }
    }

    async apply(mode) {
        const { record, fieldName } = this.props;
        let value = this.state.value;
        if (mode === "append" && this.hasCurrentValue) {
            const current = String(record.data[fieldName]);
            value = this.isHtml ? current + value : `${current}\n\n${value}`;
        }
        await record.update({ [fieldName]: this.isHtml ? markup(value) : value });
        this.notification.add(_t("AI text inserted. Review it, then save."), { type: "info" });
        this.props.close();
    }
}
