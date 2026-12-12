# Changelog

All notable changes to FreeAll. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: SemVer.

## [0.1.0] - 2026-12-12

### Added
- Catalog of 43 high-value official offers (one-time, daily-checkin, evergreen) with JSON Schema and validator.
- One SOP per offer in `sop/`.
- `freeall` CLI: `init`, `list`, `show`, `claim`, `login`, `checkin`, `balance`, `schedule`, `report`, `serve`,
  `settings apply`, `secret`, `catalog validate|readme|linkcheck`, `mcp`. `--json` everywhere, agent exit codes.
- Adapters: PixAI, Genspark, PixVerse, Dreamina (Playwright, selectors pending live verification),
  Altare (SOP-only: its terms forbid automation), OpenRouter (official key API), generic SOP stub.
- Core: scheduler (cron / launchd / Task Scheduler, per-channel times, hourly catch-up for cooldowns),
  retry with backoff, human gate, OS-keyring credential store with encrypted-file fallback, local state.
- Bilingual single-file HTML report with a Settings panel and local `freeall serve` write-back.
- Minimal MCP server (`list_offers`, `claim`, `checkin`, `report`).
- CI (ruff + pytest), daily catalog link-check that opens a PR, issue templates.
