from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged, new_test_user
from odoo.tools import mute_logger

from ..models import pdf_stamp
from .common import SignCase
from ..models.compat import from_field, to_field


@tagged("post_install", "-at_install", "innotexia")
class TestFlow(SignCase):

    def test_sequential_flow_to_signed_pdf(self):
        request = self._request()
        alice, bob = request.signer_ids.sorted("sequence")
        request.action_send()
        self.assertEqual(request.state, "sent")
        self.assertEqual(request.original_hash, pdf_stamp.sha256(self.pdf))
        self.assertEqual((alice.state, bob.state), ("to_sign", "waiting"))
        self.assertTrue(alice.last_sent)
        mails = self.env["mail.mail"].search([("model", "=", "innotexia.sign.signer"), ("res_id", "=", alice.id)])
        self.assertTrue(mails, "an invitation is queued for the first signer")
        self.assertIn(alice._sign_path(), mails[0].body_html)
        # Bob cannot sign before Alice
        with self.assertRaises(UserError):
            bob._submit(self._values(request, bob))
        # required fields
        with self.assertRaises(ValidationError):
            alice._submit({})
        alice._submit(self._values(request, alice), ip="10.0.0.1", user_agent="TestBrowser")
        self.assertEqual(alice.state, "signed")
        self.assertEqual(alice.ip, "10.0.0.1")
        self.assertEqual(bob.state, "to_sign")
        self.assertEqual(len(alice.value_ids), 3)
        bob._submit(self._values(request, bob))
        self.assertEqual(request.state, "signed")
        final = from_field(request.signed_pdf)
        self.assertEqual(len(pdf_stamp.page_sizes(final)), 3, "two pages + the signature certificate")
        self.assertEqual(request.signed_hash, pdf_stamp.sha256(final))
        attachment = self.env["ir.attachment"].search([("res_model", "=", request._name), ("res_id", "=", request.id),
                                                       ("mimetype", "=", "application/pdf")])
        self.assertTrue(attachment)
        # a signer cannot sign twice
        with self.assertRaises(UserError):
            alice._submit(self._values(request, alice))

    def test_parallel_and_single_signer(self):
        request = self._request(sequential=False)
        request.action_send()
        self.assertEqual(set(request.signer_ids.mapped("state")), {"to_sign"})
        single = self._request(signers=1)
        self.assertEqual(single._fields_for_signer(single.signer_ids), single.field_ids,
                         "a single signer fills every field")

    def test_send_checks(self):
        request = self._request()
        request.signer_ids[1].role_id = self.customer_role
        with self.assertRaises(UserError):
            request.action_send()
        request = self._request()
        request.field_ids.filtered(lambda f: f.role_id == self.company_role).unlink()
        with self.assertRaises(UserError):
            request.action_send()
        request = self._request()
        request.field_ids[:1].page = 9
        with self.assertRaises(UserError):
            request.action_send()
        with self.assertRaises(ValidationError):
            request.field_ids[:1].x = 0.95

    def test_bad_drawing_is_refused(self):
        request = self._request(signers=1)
        request.action_send()
        signer = request.signer_ids
        values = self._values(request, signer)
        for value in values.values():
            if value.get("image"):
                value["image"] = "data:image/png;base64,bm90IGEgcG5n"
        with self.assertRaises(ValidationError):
            signer._submit(values)

    def test_refuse_cancel_reset(self):
        request = self._request()
        request.action_send()
        alice = request.signer_ids.sorted("sequence")[0]
        alice._refuse("Wrong price")
        self.assertEqual(request.state, "refused")
        self.assertEqual(alice.refuse_reason, "Wrong price")
        self.assertTrue(request.activity_ids)
        request.action_reset_draft()
        self.assertEqual(request.state, "draft")
        request.action_send()
        request.action_cancel()
        self.assertEqual(request.state, "canceled")
        with self.assertRaises(UserError):
            alice._submit(self._values(request, alice))

    def test_token(self):
        request = self._request()
        request.action_send()
        alice = request.signer_ids.sorted("sequence")[0]
        Signer = self.env["innotexia.sign.signer"]
        self.assertEqual(Signer._from_token(alice.id, alice.sudo().access_token), alice)
        self.assertFalse(Signer._from_token(alice.id, "nope"))
        self.assertFalse(Signer._from_token(alice.id, ""))
        self.assertFalse(Signer._from_token(999999, alice.sudo().access_token))
        token = alice.sudo().access_token
        request.action_cancel()
        request.action_reset_draft()
        request.action_send()
        self.assertNotEqual(alice.sudo().access_token, token, "a new sending gives new links")

    def test_otp(self):
        request = self._request(signers=1, otp=True)
        request.action_send()
        signer = request.signer_ids
        with self.assertRaises(UserError):
            signer._submit(self._values(request, signer), otp="000000")
        with patch("odoo.addons.innotexia_sign.models.sign_signer.secrets.randbelow", return_value=123456):
            signer._send_otp()
        code, wrong = "123456", "123457"
        self.assertTrue(signer.sudo().otp_hash)
        self.assertNotIn(code, signer.sudo().otp_hash, "only a keyed hash of the code is stored")
        with self.assertRaises(UserError):
            signer._submit(self._values(request, signer), otp=wrong)
        signer._submit(self._values(request, signer), otp=code)
        self.assertEqual(request.state, "signed")

    def test_cron_reminder_and_expiry(self):
        request = self._request()
        request.action_send()
        alice = request.signer_ids.sorted("sequence")[0]
        alice.sudo().last_sent = fields.Datetime.now() - timedelta(days=5)
        self.env["innotexia.sign.request"]._cron_reminders()
        self.assertGreater(alice.last_sent, fields.Datetime.now() - timedelta(hours=1))
        request.deadline = fields.Date.today() - timedelta(days=1)
        self.env["innotexia.sign.request"]._cron_reminders()
        self.assertEqual(request.state, "expired")

    def test_audit_page_fallback(self):
        request = self._request(signers=1)
        with patch.object(type(self.env["ir.actions.report"]), "_render_qweb_pdf", side_effect=OSError("no wkhtmltopdf")), \
                mute_logger("odoo.addons.innotexia_sign.models.sign_request"):
            audit = request._render_audit_pdf()
        self.assertTrue(audit.startswith(b"%PDF"))

    def test_used_role_cannot_be_deleted(self):
        self._request()
        with self.assertRaises(UserError):
            self.customer_role.unlink()
        free = self.env["innotexia.sign.role"].create({"name": "Notary"})
        free.unlink()

    def test_template_to_request(self):
        template = self.env["innotexia.sign.template"].create({
            "name": "NDA", "pdf": to_field(self.pdf), "pdf_name": "nda.pdf",
            "field_ids": [(0, 0, {"field_type": "signature", "role_id": self.customer_role.id, "page": 1,
                                  "x": 0.1, "y": 0.1, "width": 0.3, "height": 0.08})],
        })
        self.assertEqual(template.page_count, 2)
        action = template.action_new_request()
        request = self.env["innotexia.sign.request"].browse(action["res_id"])
        self.assertEqual(len(request.field_ids), 1)
        self.assertEqual(request.signer_ids.role_id, self.customer_role)
        with self.assertRaises(UserError):
            self.env["innotexia.sign.template"].create({"name": "Bad", "pdf": to_field(b"not a pdf")})

    def test_access_rules(self):
        user_a = new_test_user(self.env, "isg_a", groups="base.group_user")
        user_b = new_test_user(self.env, "isg_b", groups="base.group_user")
        self.assertTrue(user_a.has_group("innotexia_sign.group_sign_user"), "internal users can send")
        request = self.env["innotexia.sign.request"].with_user(user_a).create({"name": "Mine"})
        self.assertEqual(self.env["innotexia.sign.request"].with_user(user_b).search([("id", "=", request.id)]).ids, [])
        with self.assertRaises(AccessError):
            request.with_user(user_b).read(["name"])
        self.assertTrue(request.with_user(self.env.ref("base.user_admin")).read(["name"]))

    def test_default_sources_follow_new_apps(self):
        from ..models import sign_source
        Source = self.env["innotexia.sign.source"]
        Source.search([("model", "=", "res.partner")]).unlink()
        view = self.env["ir.ui.view"].create({
            "name": "isg_test_card", "type": "qweb", "key": "innotexia_sign.isg_test_card",
            "arch": '<t t-name="innotexia_sign.isg_test_card"><div/></t>'})
        with patch.object(sign_source, "DEFAULT_SOURCES", ["res.partner"]):
            self.env["ir.actions.report"].create({"name": "Card", "model": "res.partner", "report_type": "qweb-pdf",
                                                  "report_name": view.key})
            source = Source.search([("model", "=", "res.partner")])
            self.assertTrue(source, "installing an app with a PDF report adds its documents")
            source.unlink()
            self.env["ir.actions.report"].create({"name": "Card 2", "model": "res.partner", "report_type": "qweb-pdf",
                                                  "report_name": view.key})
            self.assertFalse(Source.search([("model", "=", "res.partner")]), "a removed type does not come back")

    def test_send_wizard_from_a_document(self):
        view = self.env["ir.ui.view"].create({
            "name": "isg_test_partner_report", "type": "qweb", "key": "innotexia_sign.isg_test_partner_report",
            "arch": '<t t-name="innotexia_sign.isg_test_partner_report"><t t-call="web.html_container">'
                    '<t t-foreach="docs" t-as="o"><div class="page"><h2 t-out="o.name"/></div></t></t></t>',
        })
        report = self.env["ir.actions.report"].create({
            "name": "Partner card", "model": "res.partner", "report_type": "qweb-pdf",
            "report_name": view.key,
        })
        source = self.env["innotexia.sign.source"].create({"model_id": self.env["ir.model"]._get("res.partner").id})
        self.assertTrue(source.action_id.binding_model_id)
        wizard = self.env["innotexia.sign.send.wizard"].with_context(
            active_model="res.partner", active_id=self.alice.id).create({"report_id": report.id})
        wizard.line_ids = [(0, 0, {"partner_id": self.alice.id, "role_id": self.customer_role.id})]
        action = wizard.action_create()
        request = self.env["innotexia.sign.request"].browse(action["res_id"])
        self.assertEqual(request.state, "sent")
        self.assertEqual((request.res_model, request.res_id), ("res.partner", self.alice.id))
        self.assertEqual(len(request.field_ids), 3, "signature, name and date on the added page")
        self.assertEqual(set(request.field_ids.mapped("page")), {request.page_count})
        source.unlink()
        self.assertFalse(self.env["ir.actions.act_window"].search([("res_model", "=", "innotexia.sign.send.wizard"),
                                                                   ("binding_model_id.model", "=", "res.partner")]))
