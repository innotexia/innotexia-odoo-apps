from datetime import timedelta

from odoo import api, fields, models


class InnotexiaAiLog(models.Model):
    _name = "innotexia.ai.log"
    _description = "AI Generation Log"
    _order = "id desc"
    _rec_name = "res_name"

    user_id = fields.Many2one("res.users", string="User", required=True, index=True,
                              default=lambda self: self.env.user, ondelete="cascade")
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, index=True)
    template_id = fields.Many2one("innotexia.ai.template", string="Template", ondelete="set null", index=True)
    provider_id = fields.Many2one("innotexia.ai.provider", string="Provider", ondelete="set null")
    provider_type = fields.Char(string="Provider type")
    model_used = fields.Char(string="AI model")
    res_model = fields.Char(string="Document model", index=True)
    res_id = fields.Integer(string="Document ID")
    res_name = fields.Char(string="Document")
    state = fields.Selection([("success", "Success"), ("error", "Error")], required=True, index=True)
    error_message = fields.Text(string="Error")
    system_prompt = fields.Text(string="Instructions sent")
    prompt = fields.Text(string="Prompt sent")
    response = fields.Text(string="Answer")
    tokens_in = fields.Integer(string="Input tokens")
    tokens_out = fields.Integer(string="Output tokens")
    tokens_total = fields.Integer(string="Total tokens", compute="_compute_tokens_total", store=True)
    duration_ms = fields.Integer(string="Duration (ms)")

    @api.depends("tokens_in", "tokens_out")
    def _compute_tokens_total(self):
        for log in self:
            log.tokens_total = log.tokens_in + log.tokens_out

    @api.model
    def _log(self, vals, system, prompt, result=None, value=None, error=None):
        """Create a log entry (as superuser: users cannot create logs directly)."""
        icp = self.env["ir.config_parameter"].sudo()
        keep_content = not icp.get_param("innotexia_ai_fields.log_no_content")
        provider = self.env["innotexia.ai.provider"].sudo().browse(vals.get("provider_id"))
        vals = dict(
            vals,
            user_id=self.env.uid,
            company_id=self.env.company.id,
            provider_type=provider.provider_type,
            model_used=provider.model_name,
            state="error" if error else "success",
            error_message=error or False,
        )
        if result:
            vals.update(tokens_in=result.get("tokens_in"), tokens_out=result.get("tokens_out"),
                        duration_ms=result.get("duration_ms"))
        if keep_content:
            vals.update(system_prompt=system, prompt=prompt, response=value or False)
        return self.sudo().create(vals)

    def action_open_document(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": self.res_model,
            "res_id": self.res_id,
            "view_mode": "form",
            "target": "current",
        }

    @api.model
    def _cron_purge(self):
        icp = self.env["ir.config_parameter"].sudo()
        days = int(icp.get_param("innotexia_ai_fields.log_retention_days") or 90)
        if days <= 0:
            return
        limit = fields.Datetime.now() - timedelta(days=days)
        self.sudo().search([("create_date", "<", limit)]).unlink()
