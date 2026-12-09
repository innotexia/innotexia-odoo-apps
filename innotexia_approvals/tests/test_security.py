from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import ApprovalCase


@tagged("post_install", "-at_install", "innotexia")
class TestSecurity(ApprovalCase):
    def test_only_current_approver_can_decide(self):
        request = self._request()
        request.action_submit()
        with self.assertRaises(AccessError):
            request.with_user(self.approver2).action_approve()
        with self.assertRaises(AccessError):
            request.with_user(self.requester).action_approve()

    def test_status_cannot_be_forced(self):
        request = self._request()
        request.action_submit()
        line = request.approver_ids.filtered(lambda a: a.user_id == self.approver1)
        with self.assertRaises(AccessError):
            line.with_user(self.approver1).write({"status": "approved"})

    def test_visibility(self):
        request = self._request()
        Request = self.env["innotexia.approval.request"]
        self.assertFalse(Request.with_user(self.outsider).search([("id", "=", request.id)]))
        self.assertTrue(Request.with_user(self.approver1).search([("id", "=", request.id)]))
        with self.assertRaises(AccessError):
            request.with_user(self.approver1).write({"title": "Hacked"})

    def test_only_owner_submits(self):
        request = self._request()
        with self.assertRaises(AccessError):
            request.with_user(self.approver1).action_submit()
