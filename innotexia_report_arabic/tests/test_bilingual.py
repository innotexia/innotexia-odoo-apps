from odoo.tests import TransactionCase, tagged
from odoo.tools.translate import xml_translate


@tagged("post_install", "-at_install", "innotexia")
class TestBilingual(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.lang"]._activate_lang("ar_001")
        cls.view = cls.env["ir.ui.view"].create({
            "name": "iar test",
            "type": "qweb",
            "key": "innotexia_report_arabic.iar_test_report",
            "arch": """<t t-name="innotexia_report_arabic.iar_test_report">
                <div class="page">
                    <t t-foreach="docs" t-as="o">
                        <h2>Hello</h2>
                        <table><tr><th>Hello</th></tr></table>
                        <p>Name: <b t-field="o.name">Sample</b> 2026</p>
                        <t t-set="greet">Hello</t><i t-out="greet"/>
                        <t t-set="title"><span>Hello</span></t><u t-out="title"/>
                    </t>
                </div>
            </t>""",
        })
        terms = []
        xml_translate(lambda term: terms.append(term), cls.view.arch_db)
        cls.view.update_field_translations("arch_db", {"ar_001": {
            term: term.replace("Hello", "مرحبا").replace("Name:", "الاسم:") for term in terms}})
        cls.report = cls.env["ir.actions.report"].create({
            "name": "IAR test",
            "model": "res.partner",
            "report_type": "qweb-html",
            "report_name": "innotexia_report_arabic.iar_test_report",
        })
        cls.partner = cls.env["res.partner"].create({"name": "Mariem Ba"})
        cls.company = cls.env.company
        cls.company.write({"iar_enabled": True, "iar_lang2": "ar_001", "iar_style": "inline", "iar_scope": "all"})

    def _html(self, lang="en_US"):
        html = self.env["ir.actions.report"].with_context(lang=lang)._render_qweb_html(
            self.report.id, self.partner.ids)[0]
        return html.decode() if isinstance(html, bytes) else str(html)

    def test_texts_get_their_translation(self):
        html = self._html()
        self.assertIn('Hello / <span class="iar_l2" dir="rtl">مرحبا</span>\u200e', html)
        self.assertIn('<span class="iar_l2" dir="rtl">الاسم:</span>', html)
        # values are never doubled; numbers stay as they are
        self.assertEqual(html.count("Mariem Ba"), 1)
        self.assertIn("2026", html)
        # a text t-set body is a value, left alone; an HTML one is translated
        self.assertIn("<i>Hello</i>", html)
        self.assertIn('<u><span>Hello / <span class="iar_l2" dir="rtl">مرحبا</span>\u200e</span></u>', html)

    def test_customer_in_second_language(self):
        self.company.partner_id.lang = "en_US"
        html = self._html("ar_001")
        self.assertIn('مرحبا / <span class="iar_l2" dir="ltr">Hello</span>\u200f', html)

    def test_stacked_layout(self):
        self.company.iar_style = "stacked"
        html = self._html()
        # column header: under the text, aligned like the cell
        self.assertIn('<th>Hello<span class="iar_l2 iar_stacked"><span dir="rtl">مرحبا</span></span>', html)
        # title: same line
        self.assertIn('<h2>Hello / <span class="iar_l2" dir="rtl">مرحبا</span>', html)

    def test_disabled_or_not_selected(self):
        self.company.iar_enabled = False
        self.assertNotIn("مرحبا", self._html())
        self.company.write({"iar_enabled": True, "iar_scope": "selected", "iar_report_ids": [(6, 0, [])]})
        self.assertNotIn("مرحبا", self._html())
        self.company.iar_report_ids = self.report
        self.assertIn("مرحبا", self._html())

    def test_inactive_second_language(self):
        self.company.iar_lang2 = "fa_IR"
        self.assertNotIn("iar_l2", self._html())
