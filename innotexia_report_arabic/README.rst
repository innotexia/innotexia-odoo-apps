=========================================
Arabic & Bilingual Reports for Community
=========================================

Print your Odoo PDF reports in two languages: each text of the report gets its
translation next to it (*Facture / فاتورة*, *Quantité / الكمية*). Invoices,
credit notes, quotations, sales and purchase orders, delivery slips and the
other PDF reports, with no change to your layouts.

Features
========

* **Every PDF report**: the standard Odoo reports and those of other apps
  (Sales, Purchase, Inventory...), no bridge module needed.
* **Any pair of languages**: French or English with Arabic by default; any
  language installed in Odoo can be the second language.
* **Arabic-speaking customers**: the document is in Arabic and the language of
  the company is printed next to it.
* **Two layouts**: on the same line (*Invoice / فاتورة*) or under the text for
  column headers and labels.
* **Amount in words in both languages**, with the right Arabic currency forms
  (أوقية، درهم، دينار، ريال، جنيه، ليرة...), the dual and the plural, and the
  khoums of the ouguiya (1 MRU = 5 khoums).
* **QR code** on customer invoices that opens the invoice in the customer
  portal (see, download, pay online).
* **All reports or a chosen list**, per company.
* Your data (product names, addresses) prints in the customer's language as
  usual; only the texts of the report are doubled.

Configuration
=============

*Invoicing / Accounting > Configuration > Settings > Arabic & Bilingual Reports*:

1. Tick **Bilingual PDF Reports** and choose the **Second Language** (Arabic
   by default). Saving installs the language and its translations if needed.
2. Choose the **Layout** and the **Reports** (all, or a list).
3. Optional: **QR Code to the Online Invoice** and Odoo's *Total amount of
   invoice in letters* (shown in both languages).
4. **Print an invoice to check**.

Technical notes
===============

* The second language is added at template level (``ir.qweb._get_template``):
  each QWeb template of the report is read in both languages and the static
  texts are paired. Values (``t-field``, ``t-out``) are never changed.
* A part of a template whose translation moved a tag keeps one language.
* Only ``account`` is required. Odoo 17.0 to 20.0.

Support
=======

Innotexia - https://innotexia.com/support - support@innotexia.com
