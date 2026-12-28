# Changelog

All notable changes to this module are documented here.

## 17.0.1.0.6 - 2026-12-28

- Support is now on WhatsApp: +222 22 10 47 43.

## 17.0.1.0.5 - 2026-12-26

### Changed
- Shorter name: Map View (the store allows 25 characters).
- Store page: updated names, prices and related apps.
- Arabic screenshots now shown right-to-left.

## 17.0.1.0.4 — 2026-12-22

- Store page: the list of free Innotexia apps now includes E-Signature for Community.

## 17.0.1.0.3 — 2026-12-20

- Store page: the list of free Innotexia apps now includes Appointments and Arabic & Bilingual Reports.

## 17.0.1.0.2 — 2026-12-10
- Arabic translation (100 %), store page in English, French and Arabic, Arabic screenshot.

## 17.0.1.0.1 — 2026-12-10
- Store page: animated trilingual demo (EN / FR / AR); special characters written as HTML entities.

## [17.0.1.0.0] - 2026-12-09

### Added
- New `osm_map` view type (Leaflet + OpenStreetMap) with clustered markers, popups and search integration.
- Map view on Contacts; works on any model through `latitude`/`longitude` or `res_partner` attributes.
- Nominatim geocoding: rate-limited (1 request/second), address fingerprint cache, "Locate now" banner,
  "Locate from address" button, optional scheduled action.
- Settings: tile server, attribution, geocoding URL, contact e-mail, automatic geolocation.
- User / Manager groups, demo data, Python and JavaScript (QUnit) tests, French translation.
