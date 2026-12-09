from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import ApprovalCase


@tagged("post_install", "-at_install", "innotexia")
class TestWorkflow(ApprovalCase):
    def test_sequential(self):
        request = self._request()
        request.action_submit()
        self.assertEqual(request.state, "pending")
        self.assertEqual(self._activities(request).user_id, self.approver1)
        self.assertTrue(request.with_user(self.approver1).user_can_approve)
        self.assertFalse(request.with_user(self.approver2).user_can_approve)

        request.with_user(self.approver1).action_approve()
        self.assertEqual(request.state, "pending")
        self.assertEqual(self._activities(request).user_id, self.approver2)

        request.with_user(self.approver2).action_approve()
        self.assertEqual(request.state, "approved")
        self.assertFalse(self._activities(request))
        self.assertTrue(request.date_decided)
        self.assertEqual(set(request.approver_ids.mapped("status")), {"approved"})

    def test_all(self):
        self.category.approval_type = "all"
        request = self._request()
        request.action_submit()
        self.assertEqual(self._activities(request).user_id, self.approver1 | self.approver2)
        request.with_user(self.approver2).action_approve()
        self.assertEqual(request.state, "pending")
        request.with_user(self.approver1).action_approve()
        self.assertEqual(request.state, "approved")

    def test_any(self):
        self.category.approval_type = "any"
        request = self._request()
        request.action_submit()
        request.with_user(self.approver2).action_approve()
        self.assertEqual(request.state, "approved")
        self.assertFalse(self._activities(request))
        status = dict(zip(request.approver_ids.user_id.ids, request.approver_ids.mapped("status")))
        self.assertEqual(status[self.approver1.id], "cancel")

    def test_refuse_with_wizard(self):
        request = self._request()
        request.action_submit()
        wizard = self.env["innotexia.approval.refuse.wizard"].with_user(self.approver1).create({
            "request_id": request.id, "reason": "Budget exceeded",
        })
        wizard.action_refuse()
        self.assertEqual(request.state, "refused")
        self.assertFalse(self._activities(request))
        self.assertIn("Budget exceeded", request.message_ids[0].body)
        with self.assertRaises(UserError):
            request.with_user(self.approver1).action_refuse(" ")

    def test_withdraw_draft_cancel(self):
        request = self._request()
        request.action_submit()
        request.action_withdraw()
        self.assertEqual(request.state, "draft")
        self.assertFalse(self._activities(request))
        request.write({"amount": 200})  # editable again
        request.action_submit()
        request.with_user(self.approver1).action_refuse("No")
        request.action_draft()
        self.assertEqual(request.state, "draft")
        request.action_cancel()
        self.assertEqual(request.state, "cancel")
        request.unlink()

    def test_requirements(self):
        with self.assertRaises(UserError):
            self._request(amount=0).action_submit()
        self.category.has_document = "required"
        request = self._request()
        with self.assertRaises(UserError):
            request.action_submit()
        self.env["ir.attachment"].create({
            "name": "quote.pdf", "raw": b"%PDF", "res_model": request._name, "res_id": request.id,
        })
        request.invalidate_recordset(["attachment_count"])
        request.action_submit()
        self.assertEqual(request.state, "pending")
        self.category.write({"has_period": "required", "has_document": "no"})
        with self.assertRaises(ValidationError):
            self._request(date_start="2026-12-10", date_end="2026-12-01")

    def test_pending_not_editable_nor_deletable(self):
        request = self._request()
        request.action_submit()
        with self.assertRaises(UserError):
            request.write({"amount": 1})
        with self.assertRaises(UserError):
            request.unlink()

    def test_to_review_search(self):
        request = self._request()
        request.action_submit()
        Request = self.env["innotexia.approval.request"]
        self.assertIn(request, Request.with_user(self.approver1).search([("user_can_approve", "=", True)]))
        self.assertNotIn(request, Request.with_user(self.approver2).search([("user_can_approve", "=", True)]))
        self.assertEqual(self.category.with_user(self.approver1).to_review_count, 1)
