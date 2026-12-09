from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

REQUEST_STATES = [
    ("draft", "Draft"),
    ("pending", "Submitted"),
    ("approved", "Approved"),
    ("refused", "Refused"),
    ("cancel", "Cancelled"),
]
ACTIVITY = "innotexia_approvals.mail_activity_type_approval"
MANAGER = "innotexia_approvals.group_approval_manager"


class InnotexiaApprovalRequest(models.Model):
    _name = "innotexia.approval.request"
    _description = "Approval Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(string="Reference", readonly=True, copy=False, default=lambda self: _("New"))
    title = fields.Char(string="Subject", required=True, tracking=True)
    category_id = fields.Many2one("innotexia.approval.category", required=True, tracking=True,
                                  ondelete="restrict", index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    request_owner_id = fields.Many2one("res.users", string="Requested by", required=True, tracking=True,
                                       default=lambda self: self.env.user, index=True,
                                       domain=[("share", "=", False)])
    state = fields.Selection(REQUEST_STATES, default="draft", required=True, tracking=True,
                             group_expand="_expand_states", index=True)
    approval_type = fields.Selection(related="category_id.approval_type")
    description = fields.Html()
    amount = fields.Monetary(tracking=True)
    currency_id = fields.Many2one("res.currency", default=lambda self: self.env.company.currency_id)
    date = fields.Date()
    date_start = fields.Date(string="From")
    date_end = fields.Date(string="To")
    has_amount = fields.Selection(related="category_id.has_amount", string="Amount needed")
    has_date = fields.Selection(related="category_id.has_date", string="Date needed")
    has_period = fields.Selection(related="category_id.has_period", string="Period needed")
    has_document = fields.Selection(related="category_id.has_document", string="Document needed")
    approver_ids = fields.One2many("innotexia.approval.approver", "request_id", string="Approvers", copy=False)
    attachment_count = fields.Integer(string="Documents", compute="_compute_attachment_count")
    user_can_approve = fields.Boolean(compute="_compute_user_can_approve", search="_search_user_can_approve")
    is_owner = fields.Boolean(compute="_compute_is_owner")
    date_submitted = fields.Datetime(readonly=True, copy=False)
    date_decided = fields.Datetime(string="Decision date", readonly=True, copy=False)

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------
    def _expand_states(self, states, domain, *args):
        return [key for key, _label in REQUEST_STATES]

    def _compute_attachment_count(self):
        data = dict(self.env["ir.attachment"]._read_group(
            [("res_model", "=", self._name), ("res_id", "in", self.ids)], ["res_id"], ["__count"],
        ))
        for request in self:
            request.attachment_count = data.get(request.id, 0)

    @api.depends("approver_ids.status", "approver_ids.user_id")
    @api.depends_context("uid")
    def _compute_user_can_approve(self):
        for request in self:
            request.user_can_approve = request.state == "pending" and bool(
                request.approver_ids.filtered(
                    lambda a: a.user_id.id == self.env.uid and a.status == "waiting"
                )
            )

    def _search_user_can_approve(self, operator, value):
        if operator not in ("=", "!=") or not isinstance(value, bool):
            raise UserError(_("Unsupported search on 'can approve'."))
        ids = self.env["innotexia.approval.approver"].sudo().search([
            ("user_id", "=", self.env.uid), ("status", "=", "waiting"), ("request_id.state", "=", "pending"),
        ]).request_id.ids
        positive = (operator == "=") == value
        return [("id", "in" if positive else "not in", ids)]

    @api.depends_context("uid")
    def _compute_is_owner(self):
        for request in self:
            request.is_owner = request.request_owner_id.id == self.env.uid

    # ------------------------------------------------------------------
    # ORM
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("New")) == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("innotexia.approval.request") or _("New")
        requests = super().create(vals_list)
        for request in requests:
            if not request.approver_ids:
                request._copy_category_approvers()
        return requests

    @api.onchange("category_id")
    def _onchange_category_id(self):
        if self.state == "draft" and self.category_id:
            self.approver_ids = [(5, 0, 0)] + [
                (0, 0, {"user_id": line.user_id.id, "sequence": line.sequence})
                for line in self.category_id.approver_line_ids
            ]

    def _copy_category_approvers(self):
        self.ensure_one()
        self.approver_ids = [
            (0, 0, {"user_id": line.user_id.id, "sequence": line.sequence})
            for line in self.category_id.approver_line_ids
        ]

    def write(self, vals):
        protected = {"title", "category_id", "amount", "currency_id", "date", "date_start", "date_end",
                     "description", "approver_ids", "request_owner_id"}
        if protected & set(vals) and not self.env.su and not self.env.user.has_group(MANAGER):
            if self.filtered(lambda r: r.state != "draft"):
                raise UserError(_("Only draft requests can be modified. Withdraw the request first."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if any(request.state not in ("draft", "cancel") for request in self):
            raise UserError(_("Only draft or cancelled requests can be deleted."))

    @api.constrains("date_start", "date_end")
    def _check_period(self):
        for request in self:
            if request.date_start and request.date_end and request.date_start > request.date_end:
                raise ValidationError(_("The end of the period must be after its start."))

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def _check_requirements(self):
        self.ensure_one()
        missing = []
        if self.has_amount == "required" and not self.amount:
            missing.append(_("Amount"))
        if self.has_date == "required" and not self.date:
            missing.append(_("Date"))
        if self.has_period == "required" and not (self.date_start and self.date_end):
            missing.append(_("Period"))
        if missing:
            raise UserError(_("Please fill in: %s", ", ".join(missing)))
        if self.has_document == "required" and not self.attachment_count:
            raise UserError(_("Please attach at least one document (paperclip in the chatter)."))
        if not self.approver_ids:
            raise UserError(_("Please add at least one approver."))

    def _current_waiting(self):
        """Approvers who must decide now."""
        self.ensure_one()
        pending = self.approver_ids.filtered(lambda a: a.status in ("new", "waiting"))
        if self.approval_type == "sequential":
            return pending[:1]
        return pending

    def _notify_approvers(self, approvers):
        approvers.sudo().write({"status": "waiting"})
        for approver in approvers:
            self.activity_schedule(
                ACTIVITY,
                user_id=approver.user_id.id,
                summary=_("Approval requested: %s", self.title),
            )
        self.message_subscribe(partner_ids=approvers.user_id.partner_id.ids)

    def action_submit(self):
        for request in self:
            if request.state != "draft":
                continue
            if not request.is_owner and not self.env.user.has_group(MANAGER):
                raise AccessError(_("Only the requester can submit this request."))
            request._check_requirements()
            request.approver_ids.sudo().write({"status": "new", "comment": False, "decision_date": False})
            request.write({"state": "pending", "date_submitted": fields.Datetime.now()})
            request.message_subscribe(partner_ids=request.request_owner_id.partner_id.ids)
            request.sudo()._notify_approvers(request._current_waiting())

    def _my_waiting_line(self):
        self.ensure_one()
        line = self.approver_ids.filtered(lambda a: a.user_id.id == self.env.uid and a.status == "waiting")[:1]
        if self.state != "pending" or not line:
            raise AccessError(_("You cannot decide on request %s.", self.name))
        return line

    def action_approve(self, comment=False):
        for request in self:
            line = request._my_waiting_line()
            line.sudo().write({"status": "approved", "decision_date": fields.Datetime.now(), "comment": comment})
            request.sudo().activity_feedback([ACTIVITY], user_id=self.env.uid, feedback=_("Approved"))
            request.sudo()._after_decision()
        return True

    def action_refuse(self, reason):
        if not (reason or "").strip():
            raise UserError(_("Please give a reason for the refusal."))
        for request in self:
            line = request._my_waiting_line()
            line.sudo().write({"status": "refused", "decision_date": fields.Datetime.now(), "comment": reason})
            request.sudo()._close("refused", reason)
        return True

    def _after_decision(self):
        self.ensure_one()
        lines = self.approver_ids
        if self.approval_type == "any":
            self._close("approved")
        elif all(line.status == "approved" for line in lines):
            self._close("approved")
        elif self.approval_type == "sequential":
            self._notify_approvers(self._current_waiting())

    def _close(self, state, reason=False):
        self.ensure_one()
        self.activity_unlink([ACTIVITY])
        self.approver_ids.sudo().filtered(lambda a: a.status in ("new", "waiting")).write({"status": "cancel"})
        self.write({"state": state, "date_decided": fields.Datetime.now()})
        if state == "approved":
            body = _("Request approved.")
        else:
            body = _("Request refused by %(user)s: %(reason)s", user=self.env.user.name, reason=reason)
        self.message_post(body=body, partner_ids=self.request_owner_id.partner_id.ids,
                          subtype_xmlid="mail.mt_comment")

    def action_withdraw(self):
        for request in self:
            if not request.is_owner and not self.env.user.has_group(MANAGER):
                raise AccessError(_("Only the requester can withdraw this request."))
            if request.state != "pending":
                continue
            request.sudo().activity_unlink([ACTIVITY])
            request.approver_ids.sudo().write({"status": "new", "decision_date": False, "comment": False})
            request.state = "draft"

    def action_cancel(self):
        for request in self:
            if not request.is_owner and not self.env.user.has_group(MANAGER):
                raise AccessError(_("Only the requester can cancel this request."))
            request.sudo().activity_unlink([ACTIVITY])
            request.approver_ids.sudo().filtered(lambda a: a.status in ("new", "waiting")).write({"status": "cancel"})
            request.state = "cancel"

    def action_draft(self):
        for request in self:
            if not request.is_owner and not self.env.user.has_group(MANAGER):
                raise AccessError(_("Only the requester can reset this request."))
            if request.state in ("refused", "cancel"):
                request.approver_ids.sudo().write({"status": "new", "decision_date": False, "comment": False})
                request.state = "draft"

    def action_open_refuse_wizard(self):
        self.ensure_one()
        self._my_waiting_line()
        return {
            "type": "ir.actions.act_window",
            "name": _("Refuse"),
            "res_model": "innotexia.approval.refuse.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_request_id": self.id},
        }

    def action_open_attachments(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Documents"),
            "res_model": "ir.attachment",
            "view_mode": "kanban,list,form",
            "domain": [("res_model", "=", self._name), ("res_id", "=", self.id)],
            "context": {"default_res_model": self._name, "default_res_id": self.id},
        }
