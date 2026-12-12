<div align="center">

# FreeAll

**Collect the world's high-value free offers, with your AI agent doing the legwork.**

Signup credits, daily check-ins and free tiers from the big names, all in one catalog.
Tell Claude Code, Cursor, Codex or any agent to *"run FreeAll"*. It signs you up, checks in every day and sends you a clean daily report.

[![CI](https://github.com/OWNER/FreeAll/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/FreeAll/actions/workflows/ci.yml)
[![Catalog check](https://github.com/OWNER/FreeAll/actions/workflows/catalog.yml/badge.svg)](https://github.com/OWNER/FreeAll/actions/workflows/catalog.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Agent-first](https://img.shields.io/badge/agent--first-MCP%20%7C%20CLI%20%7C%20SKILL-8A2BE2)

[中文说明](README.zh.md) · [Agent instructions](AGENTS.md) · [Contribute an offer](CONTRIBUTING.md)

<img src="docs/demo.svg" alt="FreeAll demo: the agent runs freeall init, claim, schedule and report (GIF coming soon)" width="760">

</div>

---

## Why FreeAll

Free credit is everywhere, but it's scattered. Some offers expire next week, some need a click every day,
some are free tiers you forgot you had. Hunting for them by hand takes time, and most lists are full of
tiny vendors and dead links.

FreeAll is built on one rule: **high value only.** An offer gets in if it is worth at least ~$10/month
(or ~$50 one-time), or comes from a category-leading product with real recurring value. Every entry shows what the product is, what you get, what
it asks of you (email / phone / card / ID), where it's available, when it was last checked and when it ends.

| | What it does for you |
|---|---|
| 🎯 **Curated catalog** | Official public offers from Google, AWS, Azure, Oracle, GitHub, Cloudflare, NVIDIA, Meta, JetBrains, ElevenLabs and more. One YAML file per offer, schema-validated and link-checked every day. |
| 🤖 **Agent-first** | A CLI with `--json` on every data command, an [MCP server](#mcp) and a loadable [SKILL.md](skills/freeall/SKILL.md). Your agent drives it and only interrupts you for the steps that have to be yours. |
| 🗓️ **Daily check-ins on autopilot** | Installs a cron / launchd / Task Scheduler entry at a time *you* choose (default 09:10). Handles cooldown channels, retries with backoff and spots expired logins. |
| 📊 **A report you'll actually read** | One self-contained, offline HTML page with a premium dark design, in English and Chinese: today's check-ins, holdings and their value, expiry countdowns, what needs you, onboarding progress, a 14-day trend and a settings panel. |
| 🔒 **Local and private** | Credentials stay in your OS keyring. Browser sessions live in local profiles. Nothing is uploaded, and there's no FreeAll server. |

## 60-second quickstart

```bash
git clone https://github.com/OWNER/FreeAll && cd FreeAll
pip install -e ".[browser]"          # PyPI release coming; then: pipx install "freeall[browser]"
python -m playwright install chromium  # only if FreeAll's own browser does the check-ins

freeall doctor                       # 0. checks your setup and prints the exact next steps
freeall init                         #    agent + browser, email, country, timezone, what you can provide
freeall onboard next                 # 1. the next offer to sign up for (what you get, what it needs, the SOP)
freeall onboard mark <id> --status signed_up | failed --reason "…" | needs_human --steps phone | skipped
freeall schedule --propose           # 2. "Daily check-in at 09:10, OK?" then: freeall schedule --time 09:10 --yes
freeall checkin --due                # 3. what the schedule runs every day; refreshes the report
freeall report --open                #    today's report (dark, bilingual, works offline)
```

Or just say this to your agent:

> **"Install FreeAll and follow its AGENTS.md: run `freeall doctor`, set it up for me, sign me up for what I'm eligible for, and schedule the daily check-in."**

See it without an account: `freeall report --demo --open` (or open [`report/sample.html`](report/sample.html)).

### The flow, from your side

| Step | You | Your agent runs | States you'll see |
|---|---|---|---|
| 0. Setup | Say which agent (Claude Code, Codex, Cursor, Gemini CLI, any MCP client) and whether it browses itself | `freeall doctor --json`, `freeall init --yes …` | checks ok / fix-this, ordered `steps` |
| 1. Sign up | Do phone, card, ID and captcha steps when asked | `freeall onboard next --json` → sign up → `freeall onboard mark …` | `pending` · `signed_up` · `failed` (reason, retried after 1 d / 3 d, max 3) · `needs_human` · `skipped` |
| 2. Schedule | Pick a time (default 09:10 local) | `freeall schedule --propose --json` → `freeall schedule --time HH:MM` | main run + hourly catch-up (or agent runs: main, cooldown second pass, 20:10 sweep), ≤3 retries/day |
| 3. Every day | Glance at the report | `freeall checkin --due` or `plan` → check in → `record` → `report` | `ok` · `already` · `failed` · `needs_user` · `login_expired` · `reminder` |

A sign-up that failed carries forward: its daily check-in isn't due until the sign-up works, and the report shows why.

## Red lines (non-negotiable)

1. **Official public offers only.** No leaked codes, exploits, resold accounts or grey-market "free" access.
2. **One person, one account.** No multi-accounting, and no virtual, borrowed or fake identities.
3. **No bypassing.** FreeAll never gets around captchas, risk controls, KYC or rate limits.
4. **The human does phone, card, ID and captcha.** Always. FreeAll pauses and waits. It will refuse to store card or ID data.
5. **Terms of Service win.** If a site forbids automation, its adapter is marked `tos: forbidden` and FreeAll only sends you a reminder with a link. Altare is one example.

Pull requests that break these rules are closed.

## Commands

| Command | What it does |
|---|---|
| `freeall doctor [--agent …] [--browser playwright\|agent]` | Checks Python, FREEALL_HOME, config, timezone, Playwright, the OS scheduler and the MCP command; prints ordered next steps and the questions to ask you. Start here. |
| `freeall init` | Setup: agent + browser, emails, region, timezone, accepted requirements. Writes `~/.freeall/config.yaml`. |
| `freeall list [--eligible] [--group …] [--category …]` | Browse the catalog (group, cadence, value, needs, region, expiry, verified). |
| `freeall show <id>` | One offer plus its step-by-step SOP. |
| `freeall onboard list \| next \| mark <id> --status …` | The sign-up queue. `next` gives the best offer to sign up for now; `mark` records `signed_up`, `failed --reason`, `needs_human --steps`, `skipped` or `pending` (reset). |
| `freeall claim <id> \| --all` | FreeAll's own browser follows each SOP: automates email-only steps and **pauses** for phone, card, ID, captcha and OAuth (exit `3`, `needs_human`). Writes the same sign-up states. |
| `freeall login <id>` | Opens a window where you sign in yourself. The session is saved in a local profile. |
| `freeall checkin [--due]` | Runs the check-in adapters with retry/backoff, flags expired logins and refreshes the report. |
| `freeall schedule --propose` · `--time HH:MM [--channel id=HH:MM]` · `--agent-managed` | Proposes a schedule (default 09:10, catch-up, retry cap, cooldown second pass), then installs cron / launchd / Task Scheduler, or saves it for your agent's own scheduler. |
| `freeall report [--date YYYY-MM-DD] [--lang zh] [--png FILE] [--open] [--demo]` | Writes the HTML report (today or a past day), optionally a PNG. |
| `freeall serve` | Serves the live report on `127.0.0.1` so the Settings panel can save changes. |
| `freeall plan` | Today's check-in work list for an agent that uses its own browser: what is due, where, with which account. |
| `freeall record <id> --status …` | Records a check-in, claim or balance that an agent (or you) did outside FreeAll's browser. |
| `freeall track <id> --account … --expires …` | Keeps the facts about something you hold: account, where to use it, status, expiry, balance. |
| `freeall import <file.json>` · `freeall accounts` | Many `track`/`record` rows at once (all-or-nothing) · everything you hold, one row each. |
| `freeall balance` · `freeall secret set` | Reads balances where an official API exists. Keys go in your OS keyring. |
| `freeall mcp` | Starts the MCP server on stdio. |

Agents: every command that returns data accepts `--json` (`login`, `serve`, `secret` and `mcp` are interactive).
Exit code `0` ok · `1` error · `2` needs an answer from the user (or a usage error) · `3` needs a human step. With `--json`, errors are JSON too (`status: error`, `message`, `hint`), never a traceback.

## The report

One self-contained HTML file (no CDN, no external requests, works offline), dark and bilingual (中文 / EN toggle):
today's check-ins with successes and failures, what you gained, what your holdings are worth, streaks, what needs
you, what to use before it ends, holdings by product type with balances, sparklines and expiry countdowns, onboarding
progress, a 14-day history chart, offers you could still claim, and the schedule settings. Filters, search and
expandable cards; animations respect `prefers-reduced-motion`. Looks right on a phone.

## Bring your own agent (no local browser needed)

FreeAll's adapters drive a local Playwright browser, but you don't have to use them. If your agent already has a
browser (a hosted browser agent, a computer-use model, or you on your phone), let it do the clicking and let
FreeAll keep the books:

```bash
freeall plan --json                                    # what is due today, the URL and the account to use
# ... your agent checks in on each site ...
freeall record pixai --status ok --gained 10000 --balance 53000 --unit credits --streak 2
freeall record altare --status ok --via human --note "claimed by hand"
freeall track deepgram-200 --account you@example.com --balance 200 --unit USD --where https://console.deepgram.com
freeall report --out ./reports --png ./reports/today.png --json
```

`record` and `track` refuse anything that looks like a secret (API keys, tokens, passwords, redeem codes): keep
those in your password manager and pass a reference with `--credential-ref`. Offers that aren't in the public
catalog (a hackathon perk, an invite) go in `~/.freeall/catalog/<id>.yaml` with the same schema; check them with
`freeall catalog validate --local`. Set `--timezone` in `freeall init` (or `FREEALL_TZ`) when FreeAll runs on a
server, so "today" is your day.

## MCP

```json
{ "mcpServers": { "freeall": { "command": "freeall-mcp" } } }
```

Tools: `doctor`, `onboard`, `onboard_mark`, `schedule_propose`, `list_offers`, `claim`, `checkin`, `plan`, `record`,
`track`, `report`. Human-only steps come back as `needs_human`. `freeall doctor --agent claude-code|codex|cursor|gemini-cli`
prints the exact registration command or config snippet for your agent.

## The catalog

Offers are grouped by product type: LLM APIs · AI image & video · Voice & audio · Coding agents & app builders ·
AI agents & assistants · Cloud, compute & hosting · Developer tools · Hackathon & event credits · Search & data.
Each row says what you get, the value, what it needs (email / phone / card / ID…), the region, the cadence
(one-time, daily, monthly, every 24 h, evergreen), when it ends and when it was last verified.
Tiers (the inclusion bar): **S** ≥ $50/mo or ≥ $200 one-time, or category-defining · **A** ≥ $10/mo or ≥ $50 one-time ·
**B** a category-leading product with real recurring value. Anything smaller stays out.

<!-- CATALOG:START -->
**46** active offers — One-time claims: **15** · Daily check-ins: **7** · Evergreen free tiers: **24**

### LLM APIs

_Call frontier and open models from your own code: chat, reasoning, long context._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| S | [Gemini API free tier](https://aistudio.google.com/api-keys) | Google's Gemini models via AI Studio API key | Free rate-limited access to Gemini Flash / Flash-Lite and Gemma models with an AI Studio key | ≈$20/mo | G | Evergreen | Global (not CN) | — | 2026-12-11 |
| S | [Qiniu Conatus free tokens](https://www.qiniu.com/ai/free-models/conatus-2026) | Qiniu's 1M-context blended model API (OpenAI/Anthropic compatible) | 100M tokens per day free during the promotion | ≈$100 | 📱 🪪 | One-time | CN | 2026-12-31 | 2026-12-12 |
| A | [Cloudflare Workers AI](https://dash.cloudflare.com) | Serverless AI inference API at the edge | 10,000 Neurons per day free on the Workers Free plan (resets 00:00 UTC), plus Workers free requests | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| A | [Fortytwo free tier](https://platform.fortytwo.network) | OpenAI-compatible LLM API with free :free models | Free tier on :free models: 3M input + 1M output tokens per day, 10 RPM / 250 requests per hour, no card | ≈$15/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| A | [ModelScope API-Inference](https://modelscope.cn/my/myaccesstoken) | Free OpenAI-compatible API for Qwen, DeepSeek, GLM, Kimi... | Daily free quota (about 2,000 calls/day class) on many open models plus free CPU notebooks | ≈$15/mo | ✉️ 🪪 | Evergreen | CN | — | 2026-12-11 |
| A | [Meta Muse Ember 1.1 free week](https://openrouter.ai/meta/muse-ember-1.1:free) | Meta's new 1M-context model, free for a launch week | $0 calls on OpenRouter (meta/muse-ember-1.1:free) and Meta API during launch week | ≈$20 | ✉️ | One-time | Global | 2026-12-14 | 2026-12-12 |
| A | [Nebius AI Builder Program](https://dev.nebius.com/builders) | Open-model inference API and GPU cloud | About $125 in credits: Token Factory $25, AI Cloud $25, plus partner credits (Tavily, Toloka) | $125 | ✉️ 📝 | One-time | Global | — | 2026-12-11 |
| A | [NVIDIA NIM free endpoints](https://build.nvidia.com) | OpenAI-compatible hosted endpoints for top open models | Dozens of 'Free Endpoint' models (Kimi, GLM, Nemotron...) at ~40 RPM for prototyping, no token billing | ≈$20/mo | ✉️ 📱 | Evergreen | Global | — | 2026-12-11 |
| A | [OpenRouter free models](https://openrouter.ai/models?max_price=0) | One API for hundreds of LLMs, incl. ':free' variants | Free ':free' models at 20 RPM and 50 requests/day (1,000/day after ever buying $10 of credit) | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| A | [Volcengine Ark new-user quota](https://console.volcengine.com/ark) | ByteDance Doubao model API platform | 500K free tokens per model across Doubao Seed models; safe mode stops at the limit | ≈$15 | 📱 | One-time | CN | — | 2026-12-11 |
| A | [Z.ai GLM Flash models](https://z.ai) | Zhipu GLM API (international) with free Flash models | GLM-4.7-Flash (200K ctx), GLM-4.6V-Flash vision, CogView/CogVideoX Flash at $0, no cap | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [Groq free plan](https://console.groq.com/keys) | Ultra-fast LLM inference API | Free access to gpt-oss-120b/20b, Qwen and Whisper with daily request caps | ≈$5/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |

### AI image & video

_Generate images and video clips from text or a reference picture._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [Google Flow](https://flow.google.com) | Google's Veo video + Nano Banana image studio | 50 credits per day (about 5 Veo 3.1 Lite clips), no rollover | ≈$15/mo | G | Evergreen | Global (not CN) | — | 2026-12-11 |
| B | [Civitai Blue Buzz](https://civitai.com/user/buzz-dashboard) | Model hub with an on-site image/video generator | Free Blue Buzz from daily rewards (first post, reactions, follows, generator feedback) plus 100 at sign-up; spend on SFW generation and LoRA training | ≈$5/mo | ✉️ | Daily | Global | — | 2026-12-12 |
| B | [Dreamina](https://dreamina.capcut.com) | CapCut's AI image and video generator (international Jimeng) | Daily free credits (about 120/day in the US; amount varies by region); claimable 24 h after the previous claim; expire end of day | ≈$8/mo | ✉️ | Every 24 h | Global | — | 2026-12-11 |
| B | [HeyGen Free plan](https://app.heygen.com) | AI avatar and talking-head video generator | 3 watermarked videos per month, up to 1 minute each, Avatar 6 and Video Agent access, no card | ≈$5/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| B | [Kling AI](https://kling.ai) | Kuaishou's AI video and image generator | Free accounts get one login credit pack per month (daily login credits are for paid plans) | ≈$3/mo | ✉️ | Monthly | Global | — | 2026-12-11 |
| B | [Krea Free](https://www.krea.ai) | Real-time AI image and video generator | 100 compute units per day, no rollover | ≈$5/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [Leonardo.Ai Free](https://app.leonardo.ai) | AI image and video generation suite | 150 fast tokens per day, no rollover | ≈$6/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [PixAI](https://pixai.art) | Anime-style AI image generator | 10,000 credits per day from the daily claim, plus a 7-day streak bonus ladder; credits do not expire | ≈$7/mo | ✉️ | Daily | Global | — | 2026-12-11 |
| B | [PixVerse](https://app.pixverse.ai) | AI video generator | 30 credits per day on first login after 00:00 UTC (same-day expiry), plus 60 at sign-up | ≈$5/mo | ✉️ | Daily | Global | — | 2026-12-11 |
| B | [Runway welcome credits](https://app.runwayml.com) | Leading AI video generation suite (Gen-4) | 125 one-time credits on the Free plan | ≈$12 | ✉️ | One-time | Global | — | 2026-12-11 |

### Voice & audio

_Speech-to-text, lifelike text-to-speech, dubbing and music generation._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| S | [Deepgram $200](https://console.deepgram.com/signup) | Speech-to-text, TTS and voice-agent API | $200 free credit, no card, credit does not expire | $200 | ✉️ | One-time | Global | — | 2026-12-11 |
| B | [ElevenLabs Free](https://elevenlabs.io/app) | Leading AI voice, TTS, dubbing and music platform | 10,000 credits per month (about 10 min of TTS); non-commercial with attribution; no rollover | ≈$3/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| B | [Suno Free](https://suno.com) | Leading AI music generator | 50 credits per day (about 10 songs on the free model); no commercial rights | ≈$6/mo | G | Evergreen | Global (not CN) | — | 2026-12-11 |

### Coding agents & app builders

_AI pair programmers and chat-to-app builders that write and ship code for you._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [GitHub Copilot Free](https://github.com/copilot) | AI pair programmer in VS Code, JetBrains and GitHub | 2,000 code completions per month plus a limited AI-credit allowance for chat and agent mode; no card | $10/mo | 🐙 | Evergreen | Global | — | 2026-12-12 |
| A | [Kiro Pro first-upgrade trial](https://app.kiro.dev) | AWS's agentic AI IDE | First Free->Pro upgrade: rest of the month free plus 500 trial credits | ≈$40 | ✉️ 💳 | One-time | Global | — | 2026-12-11 |
| B | [Bolt.new Free](https://bolt.new) | Chat-to-app full-stack builder in the browser | 1M tokens per month (300K/day cap) on the Free plan | ≈$3/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [Lovable Free](https://lovable.dev) | Chat-to-app full-stack website builder | 5 build credits per day (max 30/month) plus monthly Cloud and AI grants | ≈$7.5/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| B | [v0 Free](https://v0.app) | Vercel's AI UI / front-end generator | $5 of credits every month on the Free plan | $5/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |

### AI agents & assistants

_General agents that research, browse, write slides and answer questions._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| B | [Genspark](https://www.genspark.ai) | AI super-agent workspace (research, slides, sheets) | 100 credits per day, each grant expires 24 h later; stops after an unpublished lifetime free allowance | ≈$7.5/mo | ✉️ | Daily | Global | — | 2026-12-11 |
| B | [Manus Free](https://manus.im) | General-purpose autonomous AI agent | 300 credits refreshed daily, use-it-or-lose-it, capped at 1,500 per month | ≈$7.5/mo | ✉️ | Evergreen | Global (not CN) | — | 2026-12-11 |

### Cloud, compute & hosting

_Cloud credits, GPUs, sandboxes and always-free servers to run your projects._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| S | [AWS Free Plan up to $200](https://aws.amazon.com/free/) | AWS incl. Bedrock, EC2, Lambda | $100 credit at sign-up plus up to $100 more for 5 of 7 onboarding activities ($20 each), over 6 months | $200 | ✉️ 📱 💳 | One-time | Global | — | 2026-12-12 |
| S | [Azure free account $200](https://azure.microsoft.com/en-us/pricing/purchase-options/azure-account) | Microsoft Azure incl. Azure OpenAI / Foundry | $200 credit for 30 days, 12 months of popular services, 65+ always-free services | $200 | ✉️ 📱 💳 | One-time | Global | — | 2026-12-11 |
| S | [Docker Sandboxes $250](https://www.docker.com/c/sbx-promo/) | Cloud microVM sandboxes for coding agents | One-time $250 compute credit (instead of the standard $25); credit lasts 6 months after redemption | $250 | ✉️ 💳 | One-time | Global | 2027-01-31 | 2026-12-11 |
| S | [Google Cloud $300 trial](https://cloud.google.com/free) | Google Cloud incl. Vertex AI / Gemini | $300 credit for new customers (90 days) plus 20+ always-free products | $300 | G 💳 | One-time | Global (not CN) | — | 2026-12-11 |
| S | [Kaggle Notebooks GPU](https://www.kaggle.com/code) | Free GPU/TPU Jupyter notebooks | About 30 GPU-hours per week (P100/T4) plus TPU quota in Kaggle Notebooks | ≈$40/mo | ✉️ 📱 | Evergreen | Global | — | 2026-12-11 |
| S | [Oracle Cloud Always Free](https://signup.cloud.oracle.com) | Lifetime free cloud VMs, storage and databases | Ampere A1 ARM 2 OCPU + 12 GB, 2 AMD micro VMs, 200 GB block, 20 GB object storage, 10 TB/mo egress, 2 Autonomous DBs | ≈$30/mo | ✉️ 📱 💳 | Evergreen | Global | — | 2026-12-11 |
| A | [AMD AI Developer Program credit](https://developer.amd.com/cloud-credit/) | AMD Instinct GPU cloud for developers | Introductory $100 AMD Developer Cloud GPU credit (about 50 GPU-hours) after review | $100 | ✉️ 📝 | One-time | Global | — | 2026-12-11 |
| A | [E2B $100](https://e2b.dev) | Secure cloud sandboxes for AI agents to run code | $100 of usage credit on the Hobby plan | $100 | ✉️ 💳 | One-time | Global | — | 2026-12-11 |
| B | [Altare](https://altare.gg) ⚠️ | Free always-on cloud containers and app/game-server hosting | Always Free team resources (no expiry) plus daily Bolts: 13.33/day +0.67 per streak day (max 20); Bolts buy permanent RAM/CPU | ≈$4/mo | ✉️ | Daily | Global | — | 2026-12-11 |
| B | [Render free tier](https://dashboard.render.com/register) | PaaS for web services, static sites and Postgres | Free web service (750 h/mo, sleeps after 15 min idle), static sites, Key Value, Postgres (30 days) | ≈$7/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |

### Developer tools

_IDEs, cloud dev environments and specialised developer platforms._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| S | [JetBrains IDEs non-commercial](https://www.jetbrains.com/non-commercial) | Professional IDEs: WebStorm, Rider, CLion, RustRover, DataGrip... | Full WebStorm, Rider, CLion, RustRover, RubyMine and DataGrip free for non-commercial use (yearly renewal) | ≈$25/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| A | [GitHub Codespaces](https://github.com/codespaces) | Cloud dev environments in the browser | 120 core-hours (60 h on 2-core) and 15 GB storage per month for personal accounts | ≈$12/mo | 🐙 | Evergreen | Global | — | 2026-12-11 |

### Hackathon & event credits

_Perks for joining online hackathons and events: licences, API credits, swag._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [Cloud9 x JetBrains hackathon codes](https://cloud9.devpost.com) | Online hackathon; every registrant gets JetBrains licences | 1 All Products Pack code + 1 AI Ultimate code (2 months each) per registrant, while supplies last | ≈$120 | ✉️ | One-time | Global | 2027-01-12 | 2026-12-11 |

### Search & data

_Embeddings, reranking, web search and scraping APIs for retrieval and data work._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [Voyage AI free tokens](https://dash.voyageai.com) | Top-ranked embedding and rerank models | First 200M tokens free per model (voyage-4 family, code, rerank, multimodal) | ≈$100 | ✉️ | One-time | Global | — | 2026-12-11 |

Legend: ✉️ email · 📱 phone · 💳 card · 🪪 real-name ID · 🐙 GitHub · G Google account · 🖥️ desktop app · 📝 reviewed application · ⚠️ site forbids automation (SOP only). ≈ = FreeAll estimate. Generated by `freeall catalog readme`.
<!-- CATALOG:END -->

Values marked ≈ are FreeAll estimates. Offers change, so check `verified` and the official source before you rely on one.

## How it works

```
catalog/*.yaml ─┐            ┌─ adapters/<channel>.py  claim() · checkin() · balance()
sop/*.md ───────┼─ freeall ──┼─ core/  scheduler · retry · state · human gate · keyring store
                │   CLI/MCP  └─ report/ Jinja2 → single-file HTML
                └─ CI: schema validation, daily link-check, README table regeneration
```

Adapters are deliberately small. Browser adapters use Playwright with a per-channel persistent profile
and best-effort selectors. Each one declares `selectors_verified`, and until a maintainer has confirmed it
against the live site, results carry an `unverified_selectors` flag. API adapters use `httpx` and the
vendor's official endpoints.

## Contributing

New offers are very welcome, as long as they clear the bar: **high value, official, public**. Read
[CONTRIBUTING.md](CONTRIBUTING.md), use the *New offer* issue template or send a PR with one YAML file plus
its SOP. `freeall catalog validate` must pass.

## Disclaimer

FreeAll is not affiliated with any vendor listed. Offers are summarized from public pages and can change
without notice, so the vendor's terms always win. You are responsible for your own accounts and for
following each service's terms.

MIT © FreeAll contributors
