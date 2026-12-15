========================
MCP Server for Community
========================

**Connect Claude, ChatGPT, Cursor and other AI assistants to Odoo with MCP, read-only by default**

.. contents::
   :local:

Summary
=======

The Model Context Protocol (MCP) lets an AI assistant use outside tools. This module turns Odoo Community into
an MCP server at ``https://<your-odoo>/mcp``: Claude Code, Claude Desktop, Cursor, VS Code and other MCP
clients can then answer questions on your data ("top customers this month", "overdue invoices by customer")
and, if you allow it, update records.

* **Your rights, nothing more**: the assistant connects with an Odoo API key and works with the rights and
  record rules of the key's owner. No superuser call anywhere.
* **Read-only by default**: list models, describe fields, search, read, count, group and total.
* **Writing model by model**: create, update, chatter notes and deletion are opened per model by an
  administrator; security models (users, groups, settings, keys…) can never be changed.
* **Everything is logged**: every call (user, assistant, tool, model, records, duration, errors) is in the
  Activity log; what the assistant writes is marked in the chatter.
* **No outgoing call**: Odoo only answers; it never contacts an AI provider. The assistant pays its own AI.
* Labels and values come in the user's language (English, French, Arabic…).

Installation
============

#. Copy the ``innotexia_mcp`` folder into your addons path.
#. Restart Odoo and update the Apps list.
#. Search for "MCP Server for Community" and click *Activate*.

The address must serve a single database (``dbfilter``) and be reachable by the assistant (HTTPS
recommended on the Internet).

Configuration
=============

#. *Settings > MCP Server*: tick **MCP server**.
#. Give the group *MCP Server / User* to the people allowed to connect an assistant (administrators have it).
#. Optional: *MCP Server > Configuration > Write access* to open models to creation, update, chatter or
   deletion (deletion also needs *Allow deletion* in the settings).
#. Optional: records per call, log retention, allowed browser origins.

Usage
=====

#. *MCP Server > Connect an assistant*: click **Create my API key** and copy the key (shown once).
#. Add the server to your assistant, for example with Claude Code::

      claude mcp add --transport http odoo https://<your-odoo>/mcp \
        --header "Authorization: Bearer <your API key>"

   or in an ``mcp.json`` file (Claude Desktop, Cursor, VS Code)::

      {"mcpServers": {"odoo": {"type": "http", "url": "https://<your-odoo>/mcp",
                               "headers": {"Authorization": "Bearer <your API key>"}}}}

#. Ask your question. Follow the calls in *MCP Server > Activity log*.

Tools: ``list_models``, ``describe_model``, ``search_records``, ``read_records``, ``count_records``,
``aggregate``, and when allowed ``create_record``, ``update_record``, ``delete_record``, ``post_message``.
Resource ``odoo://context`` (user, companies, currency, installed apps) and three ready prompts (sales of the
month, overdue invoices, products to reorder).

Web assistants (ChatGPT, Claude.ai) need an OAuth sign-in: that is what **MCP Server Pro** adds, with
per-assistant policies, approval of changes and business tools.

Credits
=======

Author: Innotexia

License: LGPL-3

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
