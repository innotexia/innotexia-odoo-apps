import re

from odoo.tests import HttpCase, tagged

from ..models import pdf_stamp
from .common import PNG, patch_reports
from ..models.compat import from_field, to_field


@tagged("post_install", "-at_install", "innotexia")
class TestHttp(HttpCase):

    def setUp(self):
        super().setUp()
        patch_reports(self)
        pdf = pdf_stamp.simple_pdf(["Contract"], title="Contract")
        self.partner = self.env["res.partner"].create({"name": "Web Signer", "email": "web@example.com"})
        self.request = self.env["innotexia.sign.request"].create({
            "name": "Web contract", "pdf": to_field(pdf), "pdf_name": "web.pdf",
            "signer_ids": [(0, 0, {"partner_id": self.partner.id})],
            "field_ids": [(0, 0, {"field_type": "signature", "page": 1, "x": 0.1, "y": 0.5, "width": 0.3,
                                  "height": 0.08})],
        })
        self.request.action_send()
        self.signer = self.request.signer_ids
        self.path = self.signer._sign_path()

    def test_signing_page_and_submit(self):
        self.assertEqual(self.url_open("/sign/%s/wrongtoken" % self.signer.id).status_code, 404)
        page = self.url_open(self.path)
        self.assertEqual(page.status_code, 200)
        self.assertIn("isg_sign_app", page.text)
        pdf = self.url_open(self.path + "/pdf")
        self.assertEqual(pdf.headers["Content-Type"], "application/pdf")
        csrf = re.search(r'data-csrf="([^"]+)"', page.text).group(1)
        field = self.request.field_ids
        payload = '{"%s": {"value": "", "image": "%s"}}' % (field.id, PNG)
        res = self.url_open(self.path + "/submit", data={"csrf_token": csrf, "payload": payload})
        self.assertEqual(res.json(), {"ok": True})
        self.assertEqual(self.request.state, "signed")
        self.assertEqual(self.signer.ip, "127.0.0.1")
        done = self.url_open(self.path)
        self.assertNotIn("isg_sign_app", done.text)
        self.assertEqual(self.url_open(self.path + "/signed").headers["Content-Type"], "application/pdf")
        # verification page
        verify = self.url_open("/sign/verify")
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', verify.text).group(1)
        ok = self.url_open("/sign/verify", data={"csrf_token": csrf},
                           files={"document": ("s.pdf", from_field(self.request.signed_pdf), "application/pdf")})
        self.assertIn(self.request.reference, ok.text)
        self.assertIn("alert-success", ok.text)
        bad = self.url_open("/sign/verify", data={"csrf_token": csrf},
                            files={"document": ("x.pdf", b"%PDF-1.4 other", "application/pdf")})
        self.assertIn("alert-danger", bad.text)

    def test_refuse_over_http(self):
        page = self.url_open(self.path)
        csrf = re.search(r'data-csrf="([^"]+)"', page.text).group(1)
        res = self.url_open(self.path + "/refuse", data={"csrf_token": csrf, "reason": "No"})
        self.assertEqual(res.json(), {"ok": True})
        self.assertEqual(self.request.state, "refused")

    def test_editor_needs_login_and_saves(self):
        draft = self.request.copy({"name": "Draft"})
        url = "/sign/editor/request/%s" % draft.id
        self.assertNotIn("isg_editor_app", self.url_open(url).text)
        self.authenticate("admin", "admin")
        page = self.url_open(url)
        self.assertIn("isg_editor_app", page.text)
        csrf = re.search(r'data-csrf="([^"]+)"', page.text).group(1)
        payload = '[{"type": "date", "role_id": false, "label": "", "required": true, "page": 1, "x": 0.5, "y": 0.5, "w": 0.2, "h": 0.03}]'
        res = self.url_open(url + "/save", data={"csrf_token": csrf, "payload": payload})
        self.assertEqual(res.json()["count"], 1)
        self.assertEqual(draft.field_ids.field_type, "date")

    def test_portal_list(self):
        user = self.env["res.users"].create({
            "name": "Portal signer", "login": "isg_portal", "password": "isg_portal_pw1",
            "partner_id": self.partner.id, "group_ids": [(6, 0, [self.env.ref("base.group_portal").id])],
        })
        self.assertTrue(user)
        self.authenticate("isg_portal", "isg_portal_pw1")
        page = self.url_open("/my/signatures")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Web contract", page.text)
