from unittest.mock import patch

from odoo.tests import TransactionCase

from ..models import pdf_stamp
from ..models.compat import to_field

# 1x1 transparent PNG
PNG = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA"
       "60e6kgAAAABJRU5ErkJggg==")


def fake_report_pdf(self, report_ref, res_ids=None, data=None):
    """wkhtmltopdf cannot reach the test server from inside a test transaction: use a plain PDF."""
    return pdf_stamp.simple_pdf(["Report %s" % report_ref, "Records %s" % (res_ids,)], title="Report"), "pdf"


def patch_reports(case):
    cls = type(case.env["ir.actions.report"])
    patcher = patch.object(cls, "_render_qweb_pdf", fake_report_pdf)
    patcher.start()
    case.addCleanup(patcher.stop)


class SignCase(TransactionCase):

    def setUp(self):
        super().setUp()
        patch_reports(self)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True, mail_create_nolog=True))
        cls.pdf = pdf_stamp.stamp(pdf_stamp.simple_pdf(["Page one"], title="Contract"), [],
                                  extra_pdfs=[pdf_stamp.simple_pdf(["Page two"])])
        cls.customer_role = cls.env.ref("innotexia_sign.role_customer")
        cls.company_role = cls.env.ref("innotexia_sign.role_company")
        cls.alice = cls.env["res.partner"].create({"name": "Alice Customer", "email": "alice@example.com"})
        cls.bob = cls.env["res.partner"].create({"name": "Bob Company", "email": "bob@example.com"})

    def _request(self, sequential=True, otp=False, signers=2):
        signer_cmds = [(0, 0, {"partner_id": self.alice.id, "role_id": self.customer_role.id, "sequence": 1})]
        if signers > 1:
            signer_cmds.append((0, 0, {"partner_id": self.bob.id, "role_id": self.company_role.id, "sequence": 2}))
        return self.env["innotexia.sign.request"].create({
            "name": "Contract",
            "pdf": to_field(self.pdf),
            "pdf_name": "contract.pdf",
            "sequential": sequential,
            "otp_required": otp,
            "signer_ids": signer_cmds,
            "field_ids": [
                (0, 0, {"field_type": "signature", "role_id": self.customer_role.id, "page": 2,
                        "x": 0.1, "y": 0.2, "width": 0.3, "height": 0.08}),
                (0, 0, {"field_type": "name", "role_id": self.customer_role.id, "page": 2,
                        "x": 0.1, "y": 0.3, "width": 0.3, "height": 0.03}),
                (0, 0, {"field_type": "checkbox", "role_id": self.customer_role.id, "page": 2, "required": False,
                        "x": 0.1, "y": 0.4, "width": 0.03, "height": 0.02}),
                (0, 0, {"field_type": "signature", "role_id": self.company_role.id, "page": 2,
                        "x": 0.5, "y": 0.2, "width": 0.3, "height": 0.08}),
            ],
        })

    def _values(self, request, signer):
        out = {}
        for field in request._fields_for_signer(signer):
            if field.field_type == "signature":
                out[str(field.id)] = {"value": "", "image": PNG}
            elif field.field_type == "name":
                out[str(field.id)] = {"value": signer.partner_id.name, "image": PNG}
            elif field.field_type == "checkbox":
                out[str(field.id)] = {"value": "1"}
        return out
