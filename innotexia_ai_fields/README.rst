=========================
AI Fields for Community
=========================

**Generate texts with OpenAI, Gemini, Anthropic or Ollama on any text or HTML field.**

.. contents::
   :local:

Summary
=======

A *Generate with AI* button (magic wand) appears next to the Char, Text or HTML fields
configured in prompt templates. Users add optional instructions, generate, review,
then replace or append the field content.

* Providers: OpenAI, Anthropic, Google Gemini, Ollama (local), any OpenAI-compatible API,
  and a Demo provider (no AI, no network) to try the module.
* Prompt templates with validated placeholders: ``{{name}}``, ``{{partner_id.city}}``,
  ``{{user.name}}``, ``{{company.name}}``, ``{{today}}``.
* Security: API keys readable by AI managers only, per-template groups, multi-company rules,
  values read with the user's access rights, HTML output sanitized, daily quota per user.
* Audit log of every call (tokens, duration, status) with retention and content-free option.

Installation
============

#. Copy ``innotexia_ai_fields`` into your addons path
   (depends on ``web`` and ``base_setup``; Python: ``requests``).
#. Restart Odoo, update the Apps list, install *AI Fields*.

Configuration
=============

#. Give *AI Fields / User* or *Manager* to your users.
#. *AI Fields > Configuration > Providers*: add a provider with your API key and model,
   click *Test connection*, set it as default.
#. *AI Fields > Configuration > Prompt Templates*: choose model, field and request.
#. *Settings > AI Fields*: daily limit, log retention, content-free logs.

Usage
=====

Open a record, click the magic-wand button next to the field, generate, review,
*Replace* or *Append*, save. Logs: *AI Fields > Generations*.

Network calls
=============

Only when a user clicks *Generate* (or a manager clicks *Test connection*): the Odoo server
sends the rendered request to the template's provider. No background call.

Credits
=======

Author: Innotexia. License: LGPL-3.

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
