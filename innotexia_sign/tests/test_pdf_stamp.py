from odoo.tests import BaseCase, tagged

from ..models import pdf_stamp
from .common import PNG


@tagged("post_install", "-at_install", "innotexia")
class TestPdfStamp(BaseCase):

    def test_stamp_keeps_pages_and_appends(self):
        pdf = pdf_stamp.simple_pdf(["Hello"], title="Doc")
        self.assertEqual(len(pdf_stamp.page_sizes(pdf)), 1)
        width, height = pdf_stamp.page_sizes(pdf)[0]
        self.assertAlmostEqual(width, 595, delta=1)
        self.assertAlmostEqual(height, 842, delta=1)
        items = [
            {"page": 1, "x": 0.1, "y": 0.1, "w": 0.3, "h": 0.1, "kind": "signature", "image": pdf_stamp.decode_png(PNG)},
            {"page": 1, "x": 0.1, "y": 0.3, "w": 0.3, "h": 0.03, "kind": "name", "text": "Alice"},
            {"page": 1, "x": 0.1, "y": 0.4, "w": 0.03, "h": 0.02, "kind": "checkbox", "text": "1"},
        ]
        out = pdf_stamp.stamp(pdf, items, extra_pdfs=[pdf_stamp.simple_pdf(["Audit"])])
        self.assertTrue(out.startswith(b"%PDF"))
        self.assertEqual(len(pdf_stamp.page_sizes(out)), 2)
        self.assertNotEqual(pdf_stamp.sha256(out), pdf_stamp.sha256(pdf))
        self.assertEqual(len(pdf_stamp.sha256(out)), 64)

    def test_decode_png_rejects_garbage(self):
        self.assertTrue(pdf_stamp.decode_png(PNG).startswith(b"\x89PNG"))
        for bad in ("", "data:image/jpeg;base64,AAAA", "data:image/png;base64,QUJD", "data:image/png;base64,***"):
            with self.assertRaises(ValueError):
                pdf_stamp.decode_png(bad)

    def test_signature_page(self):
        page = pdf_stamp.signature_page("S00042 مثال", [(0.08, 0.16, "Customer"), (0.54, 0.16, "الشركة")], 0.08, 0.03, 0.4)
        self.assertEqual(len(pdf_stamp.page_sizes(page)), 1)
