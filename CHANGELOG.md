# Changelog

All notable changes to FreeAll. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: SemVer.

## [Unreleased]

### Added
- External-agent path: `freeall plan`, `record`, `track`, `import`, `accounts`, and MCP tools `plan`, `record`,
  `track`. Agents with their own browser do the check-in; FreeAll keeps state and builds the report.
- Secret guard: `record`/`track`/`import` refuse values that look like API keys, tokens, passwords or redeem codes.
- Local offer overlay in `FREEALL_HOME/catalog/` and `freeall catalog validate --local [--json]`.
- User timezone (`init --timezone`, `timezone:` in config, `FREEALL_TZ`) decides "today".
- Report: accounts on each asset, assets grouped by category, "Use it before it ends" for what you hold,
  `--out DIR` (dated file + latest.html), `--png` screenshot.
- Catalog: Fortytwo free tier, HeyGen Free, Civitai Blue Buzz.

### Fixed
- A missing Playwright install failed after three backoff retries; it now fails at once with the install hint.
- A human-only (tos: forbidden) channel recorded as done was still reported as due.
- Today's "x/y check-ins" counted a monthly channel already claimed this month as missing.
- Report times followed the machine's zone instead of the user's.
- Muse Ember free week ends 2026-12-14 (Meta's announcement), not 12-15; two moved source URLs.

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
