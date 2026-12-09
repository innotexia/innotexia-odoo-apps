from odoo.tests import tagged

from .common import ApprovalCase


@tagged("post_install", "-at_install", "innotexia")
class TestInstall(ApprovalCase):
    def test_groups_and_data(self):
        user = self.env.ref("innotexia_approvals.group_approval_user")
        manager = self.env.ref("innotexia_approvals.group_approval_manager")
        self.assertIn(user, manager.implied_ids)
        for xmlid in ("category_expense", "category_purchase", "category_time_off", "category_other"):
            self.assertTrue(self.env.ref("innotexia_approvals.%s" % xmlid))

    def test_reference_and_approvers_copied(self):
        request = self._request()
        self.assertTrue(request.name.startswith("APR/"))
        self.assertEqual(request.approver_ids.user_id, self.approver1 | self.approver2)
        self.assertEqual(request.state, "draft")
