from odoo import fields, models


class InnotexiaApprovalRefuseWizard(models.TransientModel):
    _name = "innotexia.approval.refuse.wizard"
    _description = "Refuse an Approval Request"

    request_id = fields.Many2one("innotexia.approval.request", required=True, ondelete="cascade")
    reason = fields.Text(required=True)

    def action_refuse(self):
        self.ensure_one()
        self.request_id.action_refuse(self.reason)
        return {"type": "ir.actions.act_window_close"}
