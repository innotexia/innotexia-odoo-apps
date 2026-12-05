=======================
Map View for Community
=======================

**OpenStreetMap view for contacts and any model with an address or coordinates.**

.. contents::
   :local:

Summary
=======

Adds a new view type, ``osm_map``, built with Leaflet and OpenStreetMap:

* a **Map** view in Contacts, next to Kanban and List;
* clustered markers, popups with chosen fields and an *Open* button;
* the map follows the search bar (filters, groups of filters, favorites);
* address geocoding with OpenStreetMap Nominatim (max 1 request/second, cached,
  only for new or changed addresses), from a button, the map banner or a scheduled action;
* usable on any model, with coordinate fields or a many2one to a contact.

No API key needed. Free, LGPL-3.

Installation
============

#. Copy the ``innotexia_map_view`` folder into your addons path
   (depends on ``web`` and ``contacts``; Python: ``requests``).
#. Restart Odoo and update the Apps list.
#. Search for "Map View" and click *Activate*.

Configuration
=============

*Settings > Map View* (or *Contacts > Configuration > Map View*):

* **Tile server** URL and attribution (OpenStreetMap by default);
* **Geocoding service** URL (public Nominatim by default) and **contact e-mail**
  (sent in the User-Agent, as required by the OpenStreetMap usage policy);
* **Locate new addresses automatically** and the number of addresses per run.

Groups: *Map View / User* (see maps), *Map View / Manager* (settings and geocoding).

Usage
=====

* *Contacts* > map icon in the view switcher.
* *Locate now* in the banner (10 addresses immediately, the rest is queued),
  or *Locate from address* in the *Geolocation* tab of a contact.
* Filters *Not on the map* and *Address not found*.

Add a map to another model::

    <record id="sale_order_view_osm_map" model="ir.ui.view">
        <field name="model">sale.order</field>
        <field name="arch" type="xml">
            <osm_map res_partner="partner_shipping_id" limit="2000">
                <field name="partner_id"/>
                <field name="amount_total"/>
            </osm_map>
        </field>
    </record>

Attributes: ``latitude`` + ``longitude`` (float fields) **or** ``res_partner``
(many2one to ``res.partner``), optional ``limit`` (default 1000, max 5000).

Network calls
=============

* Browser -> tile server (map images).
* Odoo server -> geocoding service: street, zip, city, state and country only,
  and only when a user clicks *Locate* or when automatic geolocation is enabled.

Credits
=======

Author: Innotexia

Third-party libraries (in ``static/lib``): Leaflet 1.9.4 (BSD-2-Clause),
Leaflet.markercluster 1.5.3 (MIT). Map data © OpenStreetMap contributors.

License: LGPL-3

Support
=======

* Website: https://innotexia.com/support
* E-mail: support@innotexia.com
* Source: https://github.com/innotexia/innotexia-odoo-apps
