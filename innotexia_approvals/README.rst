==========================
Approvals for Community
==========================

**Approval requests with multi-level approvers, kanban, activities and full history.**

.. contents::
   :local:

Summary
=======

Generic approval requests (Expense, Purchase, Time Off, Other, or your own categories):

* approval rule per category: one after another, all approvers, or any approver;
* approvers copied from the category, adjustable on each draft request;
* required / optional / hidden amount, date, period and document per category;
* activities for the current approvers, notification of the decision to the requester;
* refusal with a mandatory reason, withdraw, cancel, back to draft;
* dashboard, kanban by status, "My Requests" and "To Review" menus, chatter history;
* security: only the current approver decides, users see their requests and those they approve,
  managers see all; multi-company.

Installation
============

#. Copy ``innotexia_approvals`` into your addons path (depends on ``mail``).
#. Restart Odoo, update the Apps list, install *Approvals for Community*.

Configuration
=============

#. Give *Approvals / User* or *Manager* to your users.
#. *Approvals > Configuration > Categories*: approval rule, approvers in order, required fields.

Usage
=====

* Requester: *Approvals > New Request*, fill, attach documents, *Submit*.
* Approver: *Approvals > To Review*, *Approve* or *Refuse* (with a reason).
* Manager: *Approvals > All Requests*.

Credits
=======

Author: Innotexia. License: LGPL-3.

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
