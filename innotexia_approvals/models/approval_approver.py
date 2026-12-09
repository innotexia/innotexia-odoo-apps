from odoo import _, fields, models
from odoo.exceptions import AccessError

APPROVER_STATES = [
    ("new", "Not yet"),
    ("waiting", "To approve"),
    ("approved", "Approved"),
    ("refused", "Refused"),
    ("cancel", "Cancelled"),
]


class InnotexiaApprovalApprover(models.Model):
    _name = "innotexia.approval.approver"
    _description = "Approval Approver"
    _order = "sequence, id"

    request_id = fields.Many2one("innotexia.approval.request", required=True, ondelete="cascade", index=True)
    sequence = fields.Integer(default=10)
    user_id = fields.Many2one("res.users", string="Approver", required=True, ondelete="restrict",
                              domain=[("share", "=", False)], index=True)
    status = fields.Selection(APPROVER_STATES, default="new", required=True, readonly=True)
    decision_date = fields.Datetime(readonly=True)
    comment = fields.Text(readonly=True)
    company_id = fields.Many2one(related="request_id.company_id", store=True)

    def write(self, vals):
        if {"status", "decision_date", "comment"} & set(vals) and not self.env.su:
            raise AccessError(_("Decisions can only be recorded with the Approve and Refuse buttons."))
        if not self.env.su and self.filtered(lambda a: a.request_id.state != "draft"):
            raise AccessError(_("Approvers can only be changed on draft requests."))
        return super().write(vals)
