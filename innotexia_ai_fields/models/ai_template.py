import logging
import re
from datetime import datetime, time as dtime


from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import html2plaintext, html_sanitize, plaintext2html

from .ai_adapters import AIProviderError

_logger = logging.getLogger(__name__)

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z_][\w.]*)\s*\}\}")
SPECIAL_ROOTS = {"user": "res.users", "company": "res.company"}
MAX_VALUE_CHARS = 3000
TARGET_TYPES = ("char", "text", "html")
USER = "innotexia_ai_fields.group_ai_user"
FENCE_RE = re.compile(r"^```[a-zA-Z]*\s*\n?|\n?```\s*$")


class InnotexiaAiTemplate(models.Model):
    _name = "innotexia.ai.template"
    _description = "AI Prompt Template"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", help="Leave empty to share with all companies.")
    model_id = fields.Many2one(
        "ir.model", string="Model", required=True, ondelete="cascade",
        domain=[("transient", "=", False)],
    )
    model_name = fields.Char(string="Model technical name", related="model_id.model", store=True, index=True)
    field_id = fields.Many2one(
        "ir.model.fields", string="Field to fill", required=True, ondelete="cascade",
        domain="[('model_id', '=', model_id), ('ttype', 'in', ('char', 'text', 'html')), ('store', '=', True)]",
    )
    field_name = fields.Char(string="Field technical name", related="field_id.name", store=True)
    # stored: AI users have no access to ir.model.fields
    field_type = fields.Selection(related="field_id.ttype", store=True)
    provider_id = fields.Many2one(
        "innotexia.ai.provider", string="Provider",
        help="Leave empty to use the default provider.",
    )
    provider_label = fields.Char(compute="_compute_provider_label")
    system_prompt = fields.Text(
        string="Instructions",
        default="You are a professional business writer. Be accurate, concise and do not invent facts.",
        help="Role and rules given to the AI. Placeholders are allowed.",
    )
    prompt = fields.Text(
        required=True,
        help="Request sent to the AI. Use {{field}} or {{relation.field}} to insert record values, "
        "{{user.name}}, {{company.name}} and {{today}}.",
    )
    output_format = fields.Selection(
        [("text", "Plain text"), ("html", "Formatted (HTML)")],
        compute="_compute_output_format", store=True, readonly=False,
    )
    answer_in_user_language = fields.Boolean(
        string="Answer in the user's language", default=True,
    )
    group_ids = fields.Many2many(
        "res.groups", "innotexia_ai_template_group_rel", "template_id", "group_id",
        string="Allowed groups", help="Leave empty to allow every AI user.",
    )
    log_count = fields.Integer(compute="_compute_log_count")

    @api.depends("field_id.ttype")
    def _compute_output_format(self):
        for template in self:
            template.output_format = "html" if template.field_id.ttype == "html" else "text"

    def _compute_provider_label(self):
        for template in self:
            provider = template.sudo()._effective_provider()
            template.provider_label = provider.name or _("No provider configured")

    def _compute_log_count(self):
        counts = dict(
            self.env["innotexia.ai.log"]._read_group(
                [("template_id", "in", self.ids)], ["template_id"], ["__count"]
            )
        )
        for template in self:
            template.log_count = counts.get(template, 0)

    @api.onchange("model_id")
    def _onchange_model_id(self):
        if self.field_id and self.field_id.model_id != self.model_id:
            self.field_id = False

    # ------------------------------------------------------------------
    # Placeholders
    # ------------------------------------------------------------------
    def _resolve_path(self, model_name, path):
        """Validate a dotted path; return (root_model_name, [field names])."""
        parts = path.split(".")
        if parts[0] == "today" and len(parts) == 1:
            return None, ["today"]
        if parts[0] in SPECIAL_ROOTS:
            model_name, parts = SPECIAL_ROOTS[parts[0]], parts[1:]
            if not parts:
                parts = ["display_name"]
        model = self.env[model_name]
        for index, name in enumerate(parts):
            field = model._fields.get(name)
            if not field:
                raise ValidationError(_("Unknown field '%(field)s' in placeholder {{%(path)s}}.",
                                        field=name, path=path))
            if index < len(parts) - 1:
                if not field.relational:
                    raise ValidationError(_("'%(field)s' is not a relation in {{%(path)s}}.",
                                            field=name, path=path))
                model = self.env[field.comodel_name]
        return model_name, parts

    @api.constrains("model_id", "field_id", "prompt", "system_prompt")
    def _check_template(self):
        for template in self:
            if template.field_id.model_id != template.model_id:
                raise ValidationError(_("The field must belong to the selected model."))
            if template.field_id.ttype not in TARGET_TYPES:
                raise ValidationError(_("Only Char, Text and HTML fields can be generated."))
            for text in (template.prompt or "", template.system_prompt or ""):
                for path in PLACEHOLDER_RE.findall(text):
                    template._resolve_path(template.model_id.model, path)

    def _format_value(self, record, parts):
        """Readable value of a dotted path, read with the current user's rights."""
        holders = record
        for name in parts[:-1]:
            holders = holders.mapped(name)
        field = holders._fields[parts[-1]]
        values = []
        for holder in holders:
            value = holder[parts[-1]]
            if field.type == "html":
                text = html2plaintext(value or "", include_references=False)
            elif field.relational:
                text = ", ".join(value.mapped("display_name"))
            else:
                text = field.convert_to_display_name(value, holder)
            if text not in (False, None, ""):
                values.append(str(text))
        return ", ".join(values)[:MAX_VALUE_CHARS]

    def _render(self, text, record):
        def replace(match):
            root_model, parts = self._resolve_path(record._name, match.group(1))
            if parts == ["today"] and root_model is None:
                return fields.Date.to_string(fields.Date.context_today(self))
            root = record
            if match.group(1).split(".")[0] in SPECIAL_ROOTS:
                root = self.env.user if root_model == "res.users" else self.env.company
            return self._format_value(root, parts)

        return PLACEHOLDER_RE.sub(replace, text or "")

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------
    def _effective_provider(self):
        self.ensure_one()
        provider = self.provider_id if self.provider_id.active else self.env["innotexia.ai.provider"]
        return provider or self.env["innotexia.ai.provider"].sudo()._get_default_provider()

    def _is_allowed(self):
        self.ensure_one()
        return not self.group_ids or bool(self.group_ids & self.env.user.groups_id)

    def _build_messages(self, record, extra_instructions):
        self.ensure_one()
        rules = []
        if self.output_format == "html":
            rules.append("Answer with HTML only, using <p>, <ul>, <ol>, <li>, <strong> and <em> "
                         "tags. No <html> or <body> tag, no Markdown, no code block.")
        else:
            rules.append("Answer with plain text only, without Markdown.")
        if self.field_type == "char":
            rules.append("Answer with a single line of at most %s characters."
                         % (self.env[self.model_name]._fields[self.field_name].size or 250))
        if self.answer_in_user_language:
            lang = self.env["res.lang"]._lang_get(self.env.lang or "en_US")
            rules.append("Write in %s." % (lang.name if lang else "English"))
        rules.append("Return only the requested text, without introduction or comment.")
        system = "%s\n\n%s" % (self._render(self.system_prompt, record).strip(), "\n".join(rules))
        prompt = self._render(self.prompt, record).strip()
        if extra_instructions and extra_instructions.strip():
            prompt += "\n\nAdditional instructions: %s" % extra_instructions.strip()[:1000]
        return system.strip(), prompt

    def _postprocess(self, text):
        self.ensure_one()
        text = FENCE_RE.sub("", text.strip()).strip()
        field_type = self.field_type
        if field_type == "html":
            if self.output_format == "html":
                return html_sanitize(text)
            return plaintext2html(text)
        if self.output_format == "html":
            text = html2plaintext(text, include_references=False)
        if field_type == "char":
            text = " ".join(text.split())
            size = self.env[self.model_name]._fields[self.field_name].size
            if size:
                text = text[:size]
        return text

    def _check_quota(self):
        icp = self.env["ir.config_parameter"].sudo()
        quota = int(icp.get_param("innotexia_ai_fields.daily_quota") or 0)
        if quota <= 0:
            return
        start = datetime.combine(fields.Date.context_today(self), dtime.min)
        used = self.env["innotexia.ai.log"].sudo().search_count([
            ("user_id", "=", self.env.uid),
            ("state", "=", "success"),
            ("create_date", ">=", start),
        ])
        if used >= quota:
            raise UserError(_("You reached your daily limit of %s AI generations.", quota))

    def innotexia_generate(self, res_id, extra_instructions=""):
        """Generate a value for the template's field on record ``res_id``.

        Returns {'ok': True, 'value': ..., 'log_id': ...} or {'ok': False, 'error': ...}.
        Errors are returned (not raised) so that the call is logged.
        """
        self.ensure_one()
        if not self.env.user.has_group(USER):
            raise AccessError(_("You are not allowed to use AI generation."))
        if not self.active or not self._is_allowed():
            raise AccessError(_("You are not allowed to use this AI template."))
        record = self.env[self.model_name].browse(int(res_id)).exists()
        if not record:
            raise UserError(_("Please save the record before generating."))
        record.check_access_rights("read")
        record.check_access_rule("read")
        self._check_quota()
        # providers hold API keys: AI users cannot read them, the server uses them as superuser
        provider = self.sudo()._effective_provider()
        if not provider:
            return {"ok": False, "error": _("No AI provider is configured. Ask your AI manager.")}

        system, prompt = self._build_messages(record, extra_instructions)
        log_vals = {
            "template_id": self.id,
            "provider_id": provider.id,
            "res_model": record._name,
            "res_id": record.id,
            "res_name": record.display_name,
        }
        try:
            result = provider._adapter().generate(system, prompt)
            value = self._postprocess(result["text"])
        except AIProviderError as error:
            log = self.env["innotexia.ai.log"]._log(log_vals, system, prompt, error=str(error))
            return {"ok": False, "error": str(error), "log_id": log.id}
        except Exception as error:  # noqa: BLE001 - never leave a call unlogged
            _logger.exception("Unexpected error during AI generation")
            log = self.env["innotexia.ai.log"]._log(log_vals, system, prompt, error=repr(error))
            return {"ok": False, "error": _("Unexpected error, see the AI logs."), "log_id": log.id}
        log = self.env["innotexia.ai.log"]._log(log_vals, system, prompt, result=result, value=value)
        return {"ok": True, "value": value, "log_id": log.id}

    @api.model
    def innotexia_templates_for_user(self):
        """All templates the current user may use (loaded once by the web client)."""
        if not self.env.user.has_group(USER):
            return []
        return [
            {
                "id": t.id,
                "name": t.name,
                "model_name": t.model_name,
                "field_name": t.field_name,
                "output_format": t.output_format,
                "provider_label": t.provider_label,
            }
            for t in self.search([])
            if t._is_allowed()
        ]

    def action_view_logs(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("innotexia_ai_fields.action_ai_log")
        action["domain"] = [("template_id", "=", self.id)]
        return action


