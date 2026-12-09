from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "innotexia")
class TestTemplate(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_model = cls.env.ref("base.model_res_partner")
        cls.comment = cls.env.ref("base.field_res_partner__comment")
        cls.function = cls.env.ref("base.field_res_partner__function")
        cls.category = cls.env["res.partner.category"].create({"name": "VIP"})
        cls.partner = cls.env["res.partner"].create({
            "name": "ACME Corp", "city": "Lyon", "country_id": cls.env.ref("base.fr").id,
            "category_id": [(6, 0, cls.category.ids)], "comment": "<p>Big <b>client</b></p>",
        })

    def _template(self, prompt, field=None, **vals):
        return self.env["innotexia.ai.template"].create(dict(
            name="T", model_id=self.partner_model.id, field_id=(field or self.comment).id,
            prompt=prompt, **vals,
        ))

    def test_invalid_placeholders(self):
        for prompt in ("{{nope}}", "{{city.name}}", "{{country_id.nope}}"):
            with self.subTest(prompt=prompt), self.assertRaises(ValidationError):
                self._template(prompt)

    def test_field_must_match_model(self):
        with self.assertRaises(ValidationError):
            self.env["innotexia.ai.template"].create({
                "name": "T", "model_id": self.env.ref("base.model_res_users").id,
                "field_id": self.comment.id, "prompt": "x",
            })

    def test_render(self):
        template = self._template(
            "{{name}} | {{country_id}} | {{country_id.code}} | {{category_id}} | {{comment}} | "
            "{{user.name}} | {{company.name}} | {{today}}"
        )
        text = template._render(template.prompt, self.partner)
        parts = [p.strip() for p in text.split("|")]
        self.assertEqual(parts[:5], ["ACME Corp", "France", "FR", "VIP", "Big *client*"])
        self.assertEqual(parts[5], self.env.user.name)
        self.assertEqual(parts[6], self.env.company.name)
        self.assertRegex(parts[7], r"^\d{4}-\d{2}-\d{2}$")

    def test_messages_rules(self):
        template = self._template("Describe {{name}}")
        system, prompt = template._build_messages(self.partner, "Be brief")
        self.assertIn("HTML", system)
        self.assertTrue(prompt.startswith("Describe ACME Corp"))
        self.assertIn("Additional instructions: Be brief", prompt)
        char_template = self._template("Job of {{name}}", field=self.function)
        system, _prompt = char_template._build_messages(self.partner, "")
        self.assertIn("single line", system)
        self.assertEqual(char_template.output_format, "text")

    def test_postprocess(self):
        html_template = self._template("x")
        cleaned = html_template._postprocess("```html\n<p>Hi</p><script>alert(1)</script>\n```")
        self.assertIn("<p>Hi</p>", cleaned)
        self.assertNotIn("script", cleaned)
        html_template.output_format = "text"
        self.assertIn("<p>", html_template._postprocess("line one\nline two"))
        char_template = self._template("x", field=self.function)
        self.assertEqual(char_template._postprocess("Sales\n  Manager "), "Sales Manager")
