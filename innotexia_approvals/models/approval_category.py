from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

REQUIREMENT = [("required", "Required"), ("optional", "Optional"), ("no", "None")]
APPROVAL_TYPES = [
    ("sequential", "One after another"),
    ("all", "All approvers"),
    ("any", "Any approver"),
]


class InnotexiaApprovalCategory(models.Model):
    _name = "innotexia.approval.category"
    _description = "Approval Category"
    _order = "sequence, name, id"

    name = fields.Char(required=True, translate=True)
    description = fields.Text(translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", default=lambda self: self.env.company)
    color = fields.Integer()
    icon = fields.Char(default="fa-check-square-o", help="Font Awesome icon class, e.g. fa-money.")
    approval_type = fields.Selection(
        APPROVAL_TYPES, required=True, default="sequential",
        help="One after another: each approver decides in turn.\n"
        "All approvers: everyone must approve.\n"
        "Any approver: the first approval is enough.",
    )
    approver_line_ids = fields.One2many(
        "innotexia.approval.category.approver", "category_id", string="Approvers", copy=True,
    )
    has_amount = fields.Selection(REQUIREMENT, string="Amount", default="no", required=True)
    has_date = fields.Selection(REQUIREMENT, string="Date", default="no", required=True)
    has_period = fields.Selection(REQUIREMENT, string="Period", default="no", required=True)
    has_document = fields.Selection(REQUIREMENT, string="Document", default="optional", required=True)
    request_count = fields.Integer(compute="_compute_counts")
    to_review_count = fields.Integer(compute="_compute_counts")

    def _compute_counts(self):
        Request = self.env["innotexia.approval.request"]
        mine = dict(Request._read_group(
            [("category_id", "in", self.ids), ("request_owner_id", "=", self.env.uid)],
            ["category_id"], ["__count"],
        ))
        review = dict(Request._read_group(
            [("category_id", "in", self.ids), ("user_can_approve", "=", True)],
            ["category_id"], ["__count"],
        ))
        for category in self:
            category.request_count = mine.get(category, 0)
            category.to_review_count = review.get(category, 0)

    @api.constrains("approver_line_ids")
    def _check_approvers(self):
        for category in self:
            users = category.approver_line_ids.user_id
            if len(users) != len(category.approver_line_ids):
                raise ValidationError(_("An approver can only appear once in '%s'.", category.name))

    def action_new_request(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "innotexia.approval.request",
            "view_mode": "form",
            "target": "current",
            "context": {"default_category_id": self.id},
        }

    def action_open_requests(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("innotexia_approvals.action_approval_request_all")
        action["domain"] = [("category_id", "=", self.id)]
        action["context"] = {"default_category_id": self.id}
        return action


class InnotexiaApprovalCategoryApprover(models.Model):
    _name = "innotexia.approval.category.approver"
    _description = "Approval Category Approver"
    _order = "sequence, id"

    category_id = fields.Many2one("innotexia.approval.category", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    user_id = fields.Many2one("res.users", string="Approver", required=True, ondelete="cascade",
                              domain=[("share", "=", False)])
