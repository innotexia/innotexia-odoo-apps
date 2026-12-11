==========================
Appointments for Community
==========================

**Online booking for Community: free slots, staff and rooms, no double booking, reminders**

.. contents::
   :local:

Summary
=======

Customers book an appointment from a public page served by Odoo itself (no website app needed).
They see only the times that are really free, choose a person or let Odoo pick one, and receive
a confirmation e-mail with links to move or cancel. Each appointment is a calendar event of the
resource, so the team sees its week in the Calendar view.

For clinics, consultants, salons, garages, training rooms: any business that sells time.

Installation
============

#. Copy the ``innotexia_appointment`` folder into your addons path.
#. Restart Odoo and update the Apps list.
#. Search for "Appointments for Community" and click *Activate*. The Calendar app is installed with it.
#. Set an outgoing mail server for the confirmation and reminder e-mails.

Configuration
=============

*Appointments › Configuration › Resources*: the people, rooms or equipment that take appointments,
each one optionally linked to a user (the event then appears in the user's calendar).

*Appointments › Configuration › Appointment types*: for each type set

* the duration, the start step (every 15, 30 or 60 minutes) and the break between appointments;
* the booking rules: minimum notice, how many days ahead, time zone;
* confirmation at once or by the staff, automatic or customer-chosen resource;
* the reminder delay in hours (0 = no reminder) and the location;
* the resources and the opening hours (several ranges per day).

Copy the *Booking link* of the type, or the general page ``/book``, and share it.

Usage
=====

#. The customer opens the link, picks a type, a person (or "Anyone available") and a free time.
#. They enter their name, e-mail and phone, then confirm. The slot is checked again at that moment:
   two customers can never get the same time.
#. A confirmation e-mail is sent. From it, or from the confirmation page, the customer can move or
   cancel the appointment until the minimum notice.
#. Staff see the appointments in *Appointments › Appointments* (calendar, list, kanban), confirm the
   ones waiting, mark them done or no-show. A reminder is sent before the appointment.

The page is shown in the visitor's language (English, French and Arabic included, right-to-left supported).

Credits
=======

Author: Innotexia

License: LGPL-3

WhatsApp option
===============

The paid add-on *WhatsApp Appointment Reminders* (``innotexia_appointment_whatsapp``, 10 USD) also sends
the confirmation, the reminder and the cancellation on WhatsApp, in the customer's language, with the
link to move or cancel. No Meta account: the company's phone is linked by QR code.

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
