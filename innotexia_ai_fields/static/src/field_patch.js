/** @odoo-module **/

import { useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { patch } from "@web/core/utils/patch";
import { Field } from "@web/views/fields/field";
import { AiGenerateDialog } from "./ai_generate_dialog";

const AI_TYPES = ["char", "text", "html"];

patch(Field.prototype, {
    setup() {
        super.setup(...arguments);
        // Optional: test environments may start only a subset of services.
        const services = this.env.services || {};
        this.inxAi = services.innotexia_ai_fields || null;
        this.inxAiState = this.inxAi ? useState(this.inxAi.state) : null;
        this.inxDialog = services.dialog || null;
    },

    get inxAiTemplates() {
        const { record, name, fieldInfo } = this.props;
        if (!this.inxAi || !this.inxDialog || !fieldInfo || fieldInfo.viewType !== "form" || !record?.resModel) {
            return [];
        }
        const type = record.fields[name]?.type;
        if (!AI_TYPES.includes(type) || this.fieldComponentProps.readonly) {
            return [];
        }
        // read the reactive state so that the button appears once templates are loaded
        void this.inxAiState.loaded;
        return this.inxAi.templatesFor(record.resModel, name);
    },

    get classNames() {
        const classNames = super.classNames;
        if (this.inxAiTemplates.length) {
            classNames.o_inx_ai_field = true;
            classNames[`o_inx_ai_field_${this.type}`] = true;
        }
        return classNames;
    },

    get inxAiTitle() {
        return _t("Generate with AI");
    },

    onInxAiClick() {
        const { record, name } = this.props;
        this.inxDialog.add(AiGenerateDialog, {
            record,
            fieldName: name,
            fieldType: record.fields[name].type,
            templates: this.inxAiTemplates,
        });
    },
});
