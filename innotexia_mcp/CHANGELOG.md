# Changelog

All notable changes to this module are documented here.

## [18.0.1.0.4] - 2026-12-28

- Support is now on WhatsApp: +222 22 10 47 43.

## [18.0.1.0.3] - 2026-12-26

### Changed
- Shorter name: MCP Server for Claude (the store allows 25 characters).
- Store page: updated names, prices and related apps.

## [18.0.1.0.2] - 2026-12-22

### Changed
- Store page: the related apps now include E-Signature for Community.

## [18.0.1.0.1] - 2026-12-20

### Changed
- Store page: the list of free Innotexia apps now includes Appointments and Arabic & Bilingual Reports.

## [18.0.1.0.0] - 2026-12-15

### Added
- MCP server at `/mcp` (Streamable HTTP, JSON responses), protocol versions 2024-11-05 to 2025-11-25.
- Authentication with Odoo API keys; calls run with the key owner's rights; group "MCP Server / User".
- Read tools: list_models, describe_model, search_records, read_records, count_records, aggregate.
- Write tools opened model by model: create_record, update_record, delete_record, post_message.
- Resource `odoo://context`, three prompts, activity log with daily purge, "Connect an assistant" screen.
