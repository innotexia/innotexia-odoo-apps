"""Amounts in Arabic words, with the right currency forms.

Pure Python (no Odoo import): ``amount_in_words(1250.4, "MRU", 2)`` returns
``"فقط ألف ومئتان وخمسون أوقية وخمسان لا غير"``.

Arabic counted nouns change with the number: 1 and 2 use the singular and the
dual alone, 3 to 10 take the plural, 11 to 99 the accusative singular, and the
hundreds go back to the singular. The number itself also changes with the
gender of the noun for 1, 2 and 3 to 19.
"""

ONES_M = ["", "واحد", "اثنان", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة"]
ONES_F = ["", "واحدة", "اثنتان", "ثلاث", "أربع", "خمس", "ست", "سبع", "ثماني", "تسع"]
TEENS_M = ["عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر", "خمسة عشر",
           "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر"]
TEENS_F = ["عشر", "إحدى عشرة", "اثنتا عشرة", "ثلاث عشرة", "أربع عشرة", "خمس عشرة",
           "ست عشرة", "سبع عشرة", "ثماني عشرة", "تسع عشرة"]
TENS = ["", "", "عشرون", "ثلاثون", "أربعون", "خمسون", "ستون", "سبعون", "ثمانون", "تسعون"]
HUNDREDS = ["", "مئة", "مئتان", "ثلاثمئة", "أربعمئة", "خمسمئة", "ستمئة", "سبعمئة",
            "ثمانمئة", "تسعمئة"]
AND = " و"

# (singular, dual, plural 3-10, accusative 11-99, feminine)
SCALES = [
    ("ألف", "ألفان", "آلاف", "ألفًا", False),
    ("مليون", "مليونان", "ملايين", "مليونًا", False),
    ("مليار", "ملياران", "مليارات", "مليارًا", False),
]

DINAR = ("دينار", "ديناران", "دنانير", "دينارًا", False)
DIRHAM = ("درهم", "درهمان", "دراهم", "درهمًا", False)
RIYAL = ("ريال", "ريالان", "ريالات", "ريالًا", False)
POUND = ("جنيه", "جنيهان", "جنيهات", "جنيهًا", False)
LIRA = ("ليرة", "ليرتان", "ليرات", "ليرة", True)
FILS = ("فلس", "فلسان", "فلوس", "فلسًا", False)
CENT = ("سنت", "سنتان", "سنتات", "سنتًا", False)
CENTIME = ("سنتيم", "سنتيمان", "سنتيمات", "سنتيمًا", False)
PIASTRE = ("قرش", "قرشان", "قروش", "قرشًا", False)
HALALA = ("هللة", "هللتان", "هللات", "هللة", True)

# currency code -> (unit forms, subunit forms or None, subunits per unit or None)
# None for the number of subunits means "use the decimal places of the currency".
CURRENCIES = {
    "MRU": (("أوقية", "أوقيتان", "أوقيات", "أوقية", True), ("خمس", "خمسان", "أخماس", "خمسًا", False), 5),
    "MAD": (DIRHAM, CENTIME, None),
    "AED": (DIRHAM, FILS, None),
    "DZD": (DINAR, CENTIME, None),
    "TND": (DINAR, ("مليم", "مليمان", "مليمات", "مليمًا", False), None),
    "LYD": (DINAR, ("درهم", "درهمان", "دراهم", "درهمًا", False), None),
    "KWD": (DINAR, FILS, None),
    "BHD": (DINAR, FILS, None),
    "IQD": (DINAR, FILS, None),
    "JOD": (DINAR, FILS, None),
    "SAR": (RIYAL, HALALA, None),
    "QAR": (RIYAL, DIRHAM, None),
    "OMR": (RIYAL, ("بيسة", "بيستان", "بيسات", "بيسة", True), None),
    "YER": (RIYAL, FILS, None),
    "EGP": (POUND, PIASTRE, None),
    "SDG": (POUND, PIASTRE, None),
    "LBP": (LIRA, PIASTRE, None),
    "SYP": (LIRA, PIASTRE, None),
    "TRY": (LIRA, PIASTRE, None),
    "USD": (("دولار", "دولاران", "دولارات", "دولارًا", False), CENT, None),
    "EUR": (("يورو", "يورو", "يورو", "يورو", False), CENT, None),
    "GBP": (("جنيه إسترليني", "جنيهان إسترلينيان", "جنيهات إسترلينية", "جنيهًا إسترلينيًا", False),
            ("بنس", "بنسان", "بنسات", "بنسًا", False), None),
    "XOF": (("فرنك", "فرنكان", "فرنكات", "فرنكًا", False), None, None),
    "XAF": (("فرنك", "فرنكان", "فرنكات", "فرنكًا", False), None, None),
    "CNY": (("يوان", "يوانان", "يوانات", "يوانًا", False), None, None),
}


def _below_thousand(n, feminine=False):
    """Words for 0 < n < 1000 ('' for 0)."""
    if not n:
        return ""
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(HUNDREDS[hundreds])
    if rest:
        ones = ONES_F if feminine else ONES_M
        if rest < 10:
            parts.append(ones[rest])
        elif rest < 20:
            parts.append((TEENS_F if feminine else TEENS_M)[rest - 10])
        else:
            tens, unit = divmod(rest, 10)
            parts.append(ones[unit] + AND + TENS[tens] if unit else TENS[tens])
    return AND.join(parts)


def _counted(n, forms, number_words):
    """Number + noun with the right form. ``number_words`` is the number in words."""
    singular, dual, plural, accusative = forms[:4]
    if n == 1:
        return singular
    if n == 2:
        return dual
    last = n % 100
    if 3 <= last <= 10:
        return "%s %s" % (number_words, plural)
    if 11 <= last <= 99:
        return "%s %s" % (number_words, accusative)
    return "%s %s" % (number_words, singular)


def number_to_words(n, feminine=False):
    """Words for an integer (up to 999 999 999 999). 0 is 'صفر'."""
    n = int(n)
    if n == 0:
        return "صفر"
    if n < 0:
        return "سالب " + number_to_words(-n, feminine)
    groups = []
    while n:
        n, group = divmod(n, 1000)
        groups.append(group)
    parts = []
    for scale_index in range(len(groups) - 1, -1, -1):
        group = groups[scale_index]
        if not group:
            continue
        if scale_index == 0:
            parts.append(_below_thousand(group, feminine))
        else:
            forms = SCALES[min(scale_index, len(SCALES)) - 1]
            parts.append(_counted(group, forms, _below_thousand(group)))
    return AND.join(parts)


def _amount_with_noun(n, forms):
    if n == 1:
        return "%s %s" % (forms[0], ONES_F[1] if forms[4] else ONES_M[1])
    if n == 2:
        return forms[1]
    return _counted(n, forms, number_to_words(n, forms[4]))


def _join(text, fraction_text, integral):
    return text + AND + fraction_text if integral else fraction_text


def amount_in_words(amount, currency_code, decimal_places=2, unit_forms=None, wrap=True):
    """'فقط ... لا غير' for an amount in a currency (code like 'MRU').

    Unknown currencies: pass ``unit_forms`` (singular, dual, plural, accusative, feminine) or the
    currency name is used as is.
    """
    unit, sub, sub_count = CURRENCIES.get((currency_code or "").upper(), (None, None, None))
    unit = unit or unit_forms or (currency_code,) * 4 + (False,)
    negative = amount < 0
    amount = abs(amount)
    decimal_places = max(int(decimal_places or 0), 0)
    scaled = int(round(amount * 10 ** decimal_places))
    integral, fraction = divmod(scaled, 10 ** decimal_places) if decimal_places else (scaled, 0)
    text = _amount_with_noun(integral, unit) if integral or not fraction else "صفر " + unit[0]
    if fraction:
        if sub and sub_count:
            # subunits that are not a power of ten (1 ouguiya = 5 khoums)
            exact = fraction * sub_count / 10 ** decimal_places
            if exact == int(exact):
                text = _join(text, _amount_with_noun(int(exact), sub), integral)
            else:
                text += " و%s/%s" % (fraction, 10 ** decimal_places)
        elif sub:
            text = _join(text, _amount_with_noun(fraction, sub), integral)
        else:
            text += " و%s/%s" % (fraction, 10 ** decimal_places)
    if negative:
        text = "سالب " + text
    return "فقط %s لا غير" % text if wrap else text
