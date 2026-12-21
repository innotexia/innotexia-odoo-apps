==========================
E-Signature for Community
==========================

Have PDFs and Odoo documents signed online: place the fields on the pages,
send the link by e-mail, the signer signs on a phone or a computer, and the
signed PDF comes back with a signature certificate. No account needed for the
signer, no paid subscription.

Features
========

* **Any PDF**: upload a contract, an offer letter or a form; place
  **signature**, **initials**, **name**, **date**, **text** and **checkbox**
  fields on the pages with a drag-and-drop editor.
* **Odoo documents**: send a quotation, an invoice, a purchase order or a
  delivery slip for signature from its *Action* menu; a signature page is
  added, or reuse a template, or place the fields yourself. Other models can be
  added in *Configuration > Documents to Sign*.
* **Several signers** (customer, company, witness...) with **signing order**
  or all at the same time.
* **Mobile signing page** in the signer's language (English, French, Arabic
  with right-to-left): draw, type or upload the signature; refuse with a reason.
* **Optional code by e-mail** before signing.
* **Signed PDF** with the values on the pages and a **certificate page**
  (signers, dates, IP addresses, SHA-256 fingerprints of the original and
  signed files); attached to the request and to the Odoo document; sent to
  every signer.
* **Verification page** (``/sign/verify``): drop a PDF to check that it is a
  document signed in this database and that it was not changed.
* **Reminders** and **deadline**, **templates**, history in the chatter,
  signer documents in the **customer portal** (*My Account > Signatures*).
* Access rights: users see their requests, managers see all; multi-company.

Usage
=====

1. *E-Signature > Templates*: create a template, upload the PDF, **Edit
   Fields** and place the fields for each role.
2. **New Request**, choose the signers, **Send**.
3. Or open an invoice / quotation: *Action > Send for Signature*.
4. Follow the requests in *E-Signature > Requests*; the signed PDF is in the
   request and in the chatter of the document.

Technical notes
===============

* The signing page and the field editor are plain JavaScript pages
  (``web.assets_frontend``) using Odoo's PDF.js; values written in any script,
  Arabic included, are drawn in the browser and stamped as images.
* The PDF is stamped with ``reportlab`` and Odoo's PDF tools; the certificate
  page is a QWeb report (wkhtmltopdf) with a ``reportlab`` fallback.
* Signing links carry a random token compared in constant time; e-mail codes
  are stored as keyed hashes (10 minutes, 5 tries).
* This is a simple electronic signature with an audit trail; it is not a
  qualified signature with a certificate authority.
* Depends on ``mail`` and ``portal`` only. Odoo 17.0 to 20.0.

Support
=======

Innotexia - https://innotexia.com/support - support@innotexia.com
