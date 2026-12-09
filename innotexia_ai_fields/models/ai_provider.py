from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .ai_adapters import ADAPTERS, AIProviderError

PROVIDER_TYPES = [
    ("openai", "OpenAI"),
    ("anthropic", "Anthropic (Claude)"),
    ("gemini", "Google Gemini"),
    ("ollama", "Ollama (local)"),
    ("openai_compatible", "OpenAI-compatible API"),
    ("demo", "Demo (sample text, no AI)"),
]
MODEL_PLACEHOLDERS = {
    "openai": "e.g. the chat model name from your OpenAI dashboard",
    "anthropic": "e.g. the Claude model name from your Anthropic console",
    "gemini": "e.g. the Gemini model name from Google AI Studio",
    "ollama": "e.g. llama3.1 (a model pulled in Ollama)",
    "openai_compatible": "the model name expected by your endpoint",
    "demo": "",
}
MANAGER = "innotexia_ai_fields.group_ai_manager"


class InnotexiaAiProvider(models.Model):
    _name = "innotexia.ai.provider"
    _description = "AI Provider"
    _order = "is_default desc, sequence, id"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", help="Leave empty to share with all companies.")
    provider_type = fields.Selection(PROVIDER_TYPES, string="Provider", required=True, default="openai")
    api_key = fields.Char(string="API key", groups=MANAGER, copy=False)
    has_api_key = fields.Boolean(compute="_compute_has_api_key")
    base_url = fields.Char(
        string="Base URL",
        help="Leave empty to use the provider's official endpoint. "
        "Required for 'OpenAI-compatible API'. For Ollama: http://<host>:11434/v1",
    )
    model_name = fields.Char(string="Model")
    model_placeholder = fields.Char(compute="_compute_model_placeholder")
    temperature = fields.Float(default=0.7, digits=(3, 2), help="0 = focused, 1 = creative.")
    max_tokens = fields.Integer(string="Max answer tokens", default=800)
    timeout = fields.Integer(string="Timeout (seconds)", default=60)
    is_default = fields.Boolean(string="Default provider")
    template_count = fields.Integer(compute="_compute_template_count")

    @api.depends("provider_type")
    def _compute_model_placeholder(self):
        for provider in self:
            provider.model_placeholder = MODEL_PLACEHOLDERS.get(provider.provider_type, "")

    @api.depends_context("uid")
    def _compute_has_api_key(self):
        for provider, sudo_provider in zip(self, self.sudo()):
            provider.has_api_key = bool(sudo_provider.api_key)

    def _compute_template_count(self):
        counts = dict(
            self.env["innotexia.ai.template"]._read_group(
                [("provider_id", "in", self.ids)], ["provider_id"], ["__count"]
            )
        )
        for provider in self:
            provider.template_count = counts.get(provider, 0)

    @api.constrains("provider_type", "model_name", "base_url", "temperature", "max_tokens", "timeout")
    def _check_settings(self):
        for provider in self:
            if provider.provider_type != "demo" and not provider.model_name:
                raise ValidationError(_("Please set the model name of provider '%s'.", provider.name))
            if provider.provider_type == "openai_compatible" and not provider.base_url:
                raise ValidationError(_("An OpenAI-compatible provider needs a base URL."))
            if provider.base_url and not provider.base_url.startswith(("https://", "http://")):
                raise ValidationError(_("The base URL must start with http:// or https://."))
            if not 0 <= provider.temperature <= 2:
                raise ValidationError(_("The temperature must be between 0 and 2."))
            if provider.max_tokens <= 0 or provider.max_tokens > 32000:
                raise ValidationError(_("Max answer tokens must be between 1 and 32000."))
            if provider.timeout <= 0 or provider.timeout > 110:
                raise ValidationError(_("The timeout must be between 1 and 110 seconds."))

    @api.model_create_multi
    def create(self, vals_list):
        providers = super().create(vals_list)
        providers.filtered("is_default")[-1:]._make_unique_default()
        return providers

    def write(self, vals):
        res = super().write(vals)
        if vals.get("is_default"):
            self[-1:]._make_unique_default()
        return res

    def _make_unique_default(self):
        if not self:
            return
        others = self.search([
            ("id", "!=", self.id),
            ("is_default", "=", True),
            ("company_id", "=", self.company_id.id),
        ])
        if others:
            super(InnotexiaAiProvider, others).write({"is_default": False})

    @api.model
    def _get_default_provider(self):
        domain = [("active", "=", True), ("company_id", "in", [False, self.env.company.id])]
        return self.search(domain + [("is_default", "=", True)], limit=1) or self.search(domain, limit=1)

    def _adapter(self):
        self.ensure_one()
        provider = self.sudo()
        config = {
            "base_url": provider.base_url,
            "api_key": provider.api_key,
            "model": provider.model_name,
            "temperature": provider.temperature,
            "max_tokens": provider.max_tokens,
            "timeout": provider.timeout,
        }
        return ADAPTERS[provider.provider_type](config)

    def action_test_connection(self):
        self.ensure_one()
        if not self.env.user.has_group(MANAGER):
            raise UserError(_("Only AI managers can test providers."))
        try:
            result = self._adapter().generate(
                "You are a connection test. Answer with the single word OK.", "Answer OK."
            )
        except AIProviderError as error:
            message, kind = _("Connection failed: %s", error), "danger"
        else:
            message = _("Connection OK (%(ms)s ms). The provider answered: %(answer)s",
                        ms=result["duration_ms"], answer=result["text"][:80])
            kind = "success"
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {"message": message, "type": kind, "sticky": kind == "danger"},
        }
