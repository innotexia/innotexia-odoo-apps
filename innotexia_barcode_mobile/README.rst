============================
Mobile Barcode for Community
============================

**Scan with the phone camera: receipts, deliveries, inventory counts and product lookup**

.. contents::
   :local:

Summary
=======

A full-screen, touch-friendly barcode app for Odoo Community Inventory. Warehouse staff process
receipts, deliveries and internal transfers, count stock and look up products from a phone or a
tablet, using the **phone camera**, a **Bluetooth/USB barcode scanner** or manual entry.

* Receipts, deliveries and internal transfers: scan products, packagings, lots and serial numbers,
  see planned vs. scanned quantities, validate with or without a backorder.
* Inventory count: scan a location, then products; each scan adds one unit; apply in one tap.
* Product lookup: stock on hand, available, incoming/outgoing, price and locations.
* Sound and vibration on every scan (success, warning, error).
* No external library and no external service: the camera reader is the one shipped with Odoo.

Installation
============

#. Copy the ``innotexia_barcode_mobile`` folder into your addons path.
#. Restart Odoo and update the Apps list.
#. Search for "Mobile Barcode for Community" and click *Activate*.

Configuration
=============

* Inventory users get the app automatically (Inventory / User access right).
* *Inventory > Configuration > Settings > Barcode*: choose whether a product that is not planned in a
  transfer is added to it or refused.
* Give your products a barcode (or use the internal reference), and optionally your packagings
  and locations.
* The camera needs HTTPS (or localhost) and the browser's camera permission.

Usage
=====

#. Open the **Mobile Barcode** app (or the *Scan* button on a transfer).
#. Choose *Receipts*, *Deliveries*, *Internal* or *Inventory*, or simply scan a transfer reference.
#. Tap **Scan** to use the camera, or use a barcode scanner: products, packagings and lots are counted.
#. Tracked products ask for their lot/serial number; on a receipt a new lot number is created.
#. Tap **Validate** (create a backorder or not), or **Apply inventory** after a count.

Credits
=======

Author: Innotexia

License: LGPL-3

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
