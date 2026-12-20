from odoo.tests import BaseCase, tagged

from ..models.arabic_words import amount_in_words, number_to_words
from ..models.ir_qweb import second_lang


@tagged("post_install", "-at_install", "innotexia")
class TestArabicWords(BaseCase):
    def test_numbers(self):
        self.assertEqual(number_to_words(0), "صفر")
        self.assertEqual(number_to_words(21), "واحد وعشرون")
        self.assertEqual(number_to_words(3000), "ثلاثة آلاف")
        self.assertEqual(number_to_words(11000), "أحد عشر ألفًا")
        self.assertEqual(number_to_words(2000000), "مليونان")
        self.assertEqual(number_to_words(1250), "ألف ومئتان وخمسون")

    def test_ouguiya_and_khoums(self):
        self.assertEqual(amount_in_words(1250.4, "MRU"), "فقط ألف ومئتان وخمسون أوقية وخمسان لا غير")
        self.assertEqual(amount_in_words(1, "MRU"), "فقط أوقية واحدة لا غير")
        self.assertEqual(amount_in_words(3, "MRU", wrap=False), "ثلاث أوقيات")
        self.assertEqual(amount_in_words(13, "MRU", wrap=False), "ثلاث عشرة أوقية")
        # not a whole number of khoums: written as a fraction
        self.assertEqual(amount_in_words(1.25, "MRU", wrap=False), "أوقية واحدة و25/100")

    def test_other_currencies(self):
        self.assertEqual(amount_in_words(11, "USD", wrap=False), "أحد عشر دولارًا")
        self.assertEqual(amount_in_words(100, "MAD", wrap=False), "مئة درهم")
        self.assertEqual(amount_in_words(5, "DZD", wrap=False), "خمسة دنانير")
        self.assertEqual(amount_in_words(0.5, "EGP", wrap=False), "خمسون قرشًا")
        self.assertEqual(amount_in_words(2.5, "KWD", 3, wrap=False), "ديناران وخمسمئة فلس")
        self.assertEqual(amount_in_words(7, "XYZ", wrap=False), "سبعة XYZ")

    def test_second_lang(self):
        self.assertEqual(second_lang("ar_001|inline|fr_FR", "fr_FR"), "ar_001")
        # Arabic-speaking customer: the company language goes next to it
        self.assertEqual(second_lang("ar_001|inline|fr_FR", "ar_001"), "fr_FR")
        self.assertFalse(second_lang("ar_001|inline|", "ar_001"))
        self.assertFalse(second_lang(False, "fr_FR"))
