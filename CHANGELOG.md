# Changelog

All notable changes to FreeAll. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: SemVer.

## [Unreleased]

### README
- New opening: banner with the report's logo and wordmark, a one-line pitch, then "Why FreeAll" (the problem, what it does, what the catalog is worth, principles) and a value strip. Figures are rounded totals of the catalog's `value_usd` estimates; `tests/test_readme.py` fails if they drift more than 10% from the catalog, or if the copy claims income or a per-day dollar figure.
- Report screenshots (hero, check-ins, holdings, 14-day timeline, phone) replace the demo-GIF placeholder. All rendered from demo data by `tools/readme_assets.py`.
- `docs/logo.svg` (mark + wordmark as paths, gradient), `docs/logo-light.svg`, `docs/logo-mark.svg`.
- Report: on narrow screens the ring legend no longer sits on the first tile (new layout test).

### Polish (re-audit n1–n4)
- Monthly claims (Kling) show "Due this month / 本月待领", stay out of the day's ratio, and count as missed only on the last day of the month.
- A balance rise with no recorded gain is read as a gain, marked inferred ("按余额推算" / `~`), in per-channel and 14-day gains.
- The ring legend lists every segment. The trend column shows "New" for a single reading, otherwise "—". It is never blank.
- The 14-day chart is now a per-channel dot timeline: pre-tracking days are shaded, today is highlighted, and each row ends with its 14-day gain. Also: an animated gradient wordmark, larger secondary text with more contrast, and 5/5 shown only once.

### Fixed (external audit, 2026-12-13)
- Report: no more text drawn over text (countdown names); credits of different sites are never summed — gains are
  shown per channel with a ≈$ equivalent only where the catalog prices a unit (`unit_value`); past days show
  "missed"; one completion-rate definition; zh leftovers translated; 24-hour time fields.
- CLI: bad `config.yaml` / `state.json` / unknown ids / usage errors end in a clean message (JSON under `--json`) with
  exit 1 or 2, never a traceback; `record --at` refuses future times; `schedule` emits `CRON_TZ` and converts times for
  launchd / Task Scheduler; in `browser: agent` mode it points to `--agent-managed`; a failed sign-up re-reported
  during its back-off keeps its attempt count; blocked sign-ups are not auto-retried; `report --png` failures go to
  `png_error`.
- Catalog: `catalog validate` checks each tier against `value_usd` (`tier_basis` for category-defining offers);
  four offers re-tiered.

### Changed
- Report design: orbit hero, bento key-number tiles, action rows, channel tiles, countdown tiles, category bento with
  a dense collapsible holdings table, compact discover table, swipeable rows on phones, a history chart that starts at
  the first record, pointer-following ambient light (off with reduced motion).
- Tests: rendered-layout check (text-box intersections, overflow, contrast) at 390/768/1024/1280/1440 px; CI
  installs Chromium on Linux to run it.

### Added
- Newcomer flow: `freeall doctor [--agent] [--browser]` checks the environment and prints ordered next steps
  (MCP setup for Claude Code, Codex, Cursor, Gemini CLI); `init --agent --browser`.
- Sign-up queue `freeall onboard list|next|mark` with states pending / signed_up / failed (reason, back-off 1 d then
  3 d, gives up after 3) / needs_human (steps) / skipped. `claim` writes the same states. A check-in channel is only
  due once its sign-up is `signed_up`.
- `freeall schedule --propose` (default 09:10, catch-up, retry cap, cooldown second pass, evening sweep for
  agent-run schedules) and `--agent-managed`; failed check-ins stop after `schedule.max_attempts` (3) a day.
- Catalog: product `group` on every offer (LLM APIs, AI image & video, voice & audio, coding agents & app builders,
  AI agents & assistants, cloud/compute & hosting, developer tools, hackathon & event credits, search & data), each
  with a one-line intro; cadence and region in `list`/`show`/MCP; README tables by group with cadence and region.
- Report redesign: branded dark single-file page with logo, hero summary (check-ins, gained, holdings value,
  streak), needs-you, today, use-before-it-ends countdowns, holdings by group with sparklines, onboarding progress,
  14-day history chart, discover, settings; filters, search, expandable cards, zh/EN toggle, count-up and reveal
  animations that respect reduced motion; no external requests (CSP). `report --date` renders a past day.
- MCP tools `doctor`, `onboard`, `onboard_mark`, `schedule_propose`; `report` takes `date` and `lang`.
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
