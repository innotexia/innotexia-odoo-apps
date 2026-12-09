from odoo.tests import TransactionCase, new_test_user


class ApprovalCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = "base.group_user,innotexia_approvals.group_approval_user"
        cls.requester = new_test_user(cls.env, login="apr_requester", groups=groups)
        cls.approver1 = new_test_user(cls.env, login="apr_approver1", groups=groups)
        cls.approver2 = new_test_user(cls.env, login="apr_approver2", groups=groups)
        cls.outsider = new_test_user(cls.env, login="apr_outsider", groups=groups)
        cls.category = cls.env["innotexia.approval.category"].create({
            "name": "Test purchase",
            "approval_type": "sequential",
            "has_amount": "required",
            "has_document": "optional",
            "approver_line_ids": [
                (0, 0, {"user_id": cls.approver1.id, "sequence": 1}),
                (0, 0, {"user_id": cls.approver2.id, "sequence": 2}),
            ],
        })

    def _request(self, **vals):
        vals.setdefault("title", "Laptop")
        vals.setdefault("category_id", self.category.id)
        vals.setdefault("amount", 100)
        return self.env["innotexia.approval.request"].with_user(self.requester).create(vals)

    def _activities(self, request):
        return request.sudo().activity_ids.filtered(
            lambda a: a.activity_type_id == self.env.ref("innotexia_approvals.mail_activity_type_approval")
        )
