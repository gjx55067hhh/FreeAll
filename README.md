<div align="center">

<img src="docs/banner.png" alt="FreeAll: about $330/month of free AI & cloud credits, claimed by your agent, plus about $2,200 in one-time credits (estimates from the catalog)" width="880">

**An agent-first catalog and daily runner for the high-value free offers of the big AI and developer platforms.**

[![CI](https://github.com/gjx55067hhh/FreeAll/actions/workflows/ci.yml/badge.svg)](https://github.com/gjx55067hhh/FreeAll/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/freeall)](https://pypi.org/project/freeall/)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Agent-first](https://img.shields.io/badge/agent--first-MCP%20%7C%20CLI%20%7C%20SKILL-8A2BE2)

[中文说明](README.zh.md) · [Sample report](report/sample.html) · [Agent instructions](AGENTS.md) · [Contribute an offer](CONTRIBUTING.md)

</div>

<div align="center">

⭐ **If FreeAll saves you time or money, please give it a star — it helps others find it.**

</div>


## Why FreeAll

**The problem.** The big AI and developer platforms give a lot away, but it is scattered across the world: launch-week posts,
hackathon perks, startup programs, evergreen free tiers, credits you only get by checking in every day. Nobody can track all
of it. Sign-ups are tedious, daily check-ins get forgotten, credits quietly expire, and after a month you no longer know what
you actually hold.

**What FreeAll does.** It keeps one curated catalog of high-value, official offers, each with a step-by-step SOP. Your agent
(Claude Code, Codex, Cursor, any MCP client) works through the sign-ups and runs the daily check-ins by those SOPs,
from one scheduled run a day. Each morning a local HTML report shows what was collected, what is about to expire, and what
needs a human.

**What it is worth.** The full catalog adds up to **about $2,200 in one-time credits plus about $330/month in free quotas**.
Those are FreeAll's estimates from public pricing; many offers need a card, a phone number or a particular region, so your
own total depends on what you are eligible for. The other half of the value is time: nobody re-reads launch posts for you,
and nothing you were given expires unused.

**Principles.** One person, one account: no multi-accounting and no fake identities. No bypassing captchas, risk controls
or KYC. Sites whose terms forbid automation get a reminder, not a bot. Everything stays on your machine.

<div align="center">

| ~$2,200 | ~$330 / month | 51 | 9 |
|:---:|:---:|:---:|:---:|
| one-time credits | evergreen free quotas | curated offers | product categories |

<sub>Totals of the catalog's <code>value_usd</code> estimates, rounded. 14 one-time claims · 7 daily check-ins · 24 evergreen free tiers.</sub>

</div>

## How it works in 3 steps

1. **Set up once.** Tell your agent: *"Install FreeAll and follow its AGENTS.md."* It runs `freeall doctor`, asks what you
   can provide (email, phone, card, region) and lists the offers you qualify for.
2. **Sign up.** The agent works through the queue offer by offer. It pauses for the steps that must be yours: phone, card,
   ID and captchas.
3. **One daily run.** A single scheduled task (default 09:10, your time) checks in everywhere that has a daily reward and
   writes the report. You glance at it with your coffee.

## The daily report

One self-contained HTML file: offline, bilingual (中文 / EN), dark, and readable on a phone. These screenshots use FreeAll's
built-in demo data; open the [sample report](report/sample.html) or run `freeall report --demo --open` to click around.

<table>
<tr>
<td><img src="docs/screenshots/report-hero.png" alt="Report hero: check-ins done today, what they were worth, holdings value, streak and what needs you"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-checkins.png" alt="Today's check-ins: one card per channel with status, gain, balance and streak"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-holdings.png" alt="Holdings: everything you hold by product type, with monthly value, balances and expiry"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-timeline.png" alt="Last 14 days: one dot per channel per day, gains and completion rate"></td>
</tr>
</table>

<p align="center"><img src="docs/screenshots/report-mobile.png" alt="The same report on a 390 px phone" width="300"><br><sub>On a phone (390 px)</sub></p>

What it covers: today's check-ins and what they brought in, what your holdings are worth, streaks, what needs you, what to use
before it ends, holdings by product type with balances, sparklines and expiry countdowns, onboarding progress, a 14-day
history, offers you could still claim, and the schedule settings.

## Quickstart

```bash
git clone https://github.com/gjx55067hhh/FreeAll.git && cd FreeAll
pip install -e ".[browser]"            # PyPI release coming; then: pipx install "freeall[browser]"
python -m playwright install chromium  # only if FreeAll's own browser does the check-ins

freeall doctor                         # checks your setup and prints the exact next steps
freeall init                           # agent + browser, email, country, timezone, what you can provide
freeall onboard next                   # the next offer to sign up for: what you get, what it needs, the SOP
freeall schedule --propose             # "Daily check-in at 09:10, OK?" then: freeall schedule --time 09:10 --yes
freeall report --open                  # today's report
```

Or say this to your agent:

> **"Install FreeAll and follow its AGENTS.md: run `freeall doctor`, set it up for me, sign me up for what I'm eligible for, and schedule the daily check-in."**

### The flow, from your side

| Step | You | Your agent runs | States you'll see |
|---|---|---|---|
| 0. Setup | Say which agent and whether it browses itself | `freeall doctor --json`, `freeall init --yes …` | checks ok / fix-this, ordered `steps` |
| 1. Sign up | Do phone, card, ID and captcha steps when asked | `freeall onboard next --json` → sign up → `freeall onboard mark …` | `pending` · `signed_up` · `failed` (retried after 1 d / 3 d, max 3) · `needs_human` · `skipped` |
| 2. Schedule | Pick a time (default 09:10 local) | `freeall schedule --propose --json` → `freeall schedule --time HH:MM` | main run + hourly catch-up (or agent-managed runs), ≤3 retries/day |
| 3. Every day | Glance at the report | `freeall checkin --due` or `plan` → check in → `record` → `report` | `ok` · `already` · `failed` · `needs_user` · `login_expired` · `reminder` |

A failed sign-up carries forward: its check-in isn't due until the sign-up works, and the report says why.

## Red lines (non-negotiable)

1. **Official public offers only.** No leaked codes, exploits, resold accounts or grey-market "free" access.
2. **One person, one account.** No multi-accounting, and no virtual, borrowed or fake identities.
3. **No bypassing.** FreeAll never gets around captchas, risk controls, KYC or rate limits.
4. **The human does phone, card, ID and captcha.** Always. FreeAll pauses and waits, and refuses to store card or ID data.
5. **Terms of Service win.** A site that forbids automation is marked `tos: forbidden`; FreeAll only sends a reminder with a link (Altare is one example).

Pull requests that break these rules are closed.

## Commands

| Command | What it does |
|---|---|
| `freeall doctor [--agent …] [--browser playwright\|agent]` | Checks Python, config, timezone, Playwright, the OS scheduler and MCP; prints ordered next steps. Start here. |
| `freeall init` | Agent + browser, emails, region, timezone, accepted requirements → `~/.freeall/config.yaml`. |
| `freeall list [--eligible] [--group …] [--category …]` · `freeall show <id>` | Browse the catalog · one offer plus its SOP. |
| `freeall onboard list \| next \| mark <id> --status …` | The sign-up queue: `signed_up`, `failed --reason`, `needs_human --steps`, `skipped`, `pending`. |
| `freeall claim <id> \| --all` · `freeall login <id>` | FreeAll's own browser follows the SOP and **pauses** for human steps (exit `3`) · sign in yourself into a saved local profile. |
| `freeall checkin [--due]` | Runs the check-in adapters with retry/backoff, flags expired logins, refreshes the report. |
| `freeall schedule --propose` · `--time HH:MM [--channel id=HH:MM]` · `--agent-managed` | Proposes and installs cron / launchd / Task Scheduler, or hands the schedule to your agent. |
| `freeall report [--date …] [--lang zh] [--png FILE] [--open] [--demo]` · `freeall serve` | Writes the HTML report · serves it on `127.0.0.1` so the Settings panel can save. |
| `freeall plan` · `freeall record <id> --status …` | Today's work list for an agent with its own browser · record what it did. |
| `freeall track <id> …` · `freeall import <file.json>` · `freeall accounts` | Keep the facts about what you hold: account, where to use it, balance, expiry. |
| `freeall balance` · `freeall secret set` · `freeall mcp` | Balances from official APIs · keys into your OS keyring · the MCP server on stdio. |

Every data command accepts `--json` (`login`, `serve`, `secret` and `mcp` are interactive). Exit codes: `0` ok · `1` error ·
`2` needs an answer from you · `3` needs a human step. With `--json`, errors are JSON too (`status`, `message`, `hint`).

## Bring your own agent (no local browser needed)

If your agent already has a browser (a hosted browser agent, a computer-use model, or you on your phone), let it click and let
FreeAll keep the books:

```bash
freeall plan --json                                    # what is due today, the URL and the account to use
freeall record pixai --status ok --gained 10000 --balance 53000 --unit credits --streak 2
freeall record altare --status ok --via human --note "claimed by hand"
freeall track deepgram-200 --account you@example.com --balance 200 --unit USD --where https://console.deepgram.com
freeall report --out ./reports --png ./reports/today.png --json
```

`record` and `track` refuse anything that looks like a secret (API keys, tokens, passwords, redeem codes); pass a reference
with `--credential-ref` instead. Private offers (a hackathon perk, an invite) go in `~/.freeall/catalog/<id>.yaml` with the same
schema (`freeall catalog validate --local`). On a server, set `--timezone` in `freeall init` (or `FREEALL_TZ`) so "today" is your day.

## MCP

```json
{ "mcpServers": { "freeall": { "command": "freeall-mcp" } } }
```

Tools: `doctor`, `onboard`, `onboard_mark`, `schedule_propose`, `list_offers`, `claim`, `checkin`, `plan`, `record`, `track`,
`report`. Human-only steps come back as `needs_human`. `freeall doctor --agent claude-code|codex|cursor|gemini-cli` prints the
exact registration command for your agent.

## The catalog

The bar is **high value only**: an offer gets in at ≥ $10/month or ≥ $50 one-time, or as a category-leading product with real
recurring value. Tiers: **S** ≥ $50/mo or ≥ $200 one-time, or category-defining · **A** ≥ $10/mo or ≥ $50 one-time ·
**B** category-leading with real recurring value. Each row says what you get, the value, what it needs, the region, the
cadence, when it ends and when it was last verified. One YAML file per offer, schema-validated and link-checked daily.

<!-- CATALOG:START -->
**51** active offers — One-time claims: **18** · Daily check-ins: **7** · Evergreen free tiers: **26**

### LLM APIs

_Call frontier and open models from your own code: chat, reasoning, long context._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| S | [Gemini API free tier](https://aistudio.google.com/api-keys) | Google's Gemini models via AI Studio API key | Free rate-limited access to Gemini Flash / Flash-Lite and Gemma models with an AI Studio key | ≈$20/mo | G | Evergreen | Global (not CN) | — | 2026-12-11 |
| A | [Cloudflare Workers AI](https://dash.cloudflare.com) | Serverless AI inference API at the edge | 10,000 Neurons per day free on the Workers Free plan (resets 00:00 UTC), plus Workers free requests | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| A | [Fortytwo free tier](https://platform.fortytwo.network) | OpenAI-compatible LLM API with free :free models | Free tier on :free models: 3M input + 1M output tokens per day, 10 RPM / 250 requests per hour, no card | ≈$15/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| A | [ModelScope API-Inference](https://modelscope.cn/my/myaccesstoken) | Free OpenAI-compatible API for Qwen, DeepSeek, GLM, Kimi... | Daily free quota (about 2,000 calls/day class) on many open models plus free CPU notebooks | ≈$15/mo | ✉️ 🪪 | Evergreen | CN | — | 2026-12-11 |
| A | [Nebius AI Builder Program](https://dev.nebius.com/builders) | Open-model inference API and GPU cloud | About $125 in credits: Token Factory $25, AI Cloud $25, plus partner credits (Tavily, Toloka) | $125 | ✉️ 📝 | One-time | Global | — | 2026-12-11 |
| A | [NVIDIA NIM free endpoints](https://build.nvidia.com) | OpenAI-compatible hosted endpoints for top open models | Dozens of 'Free Endpoint' models (Kimi, GLM, Nemotron...) at ~40 RPM for prototyping, no token billing | ≈$20/mo | ✉️ 📱 | Evergreen | Global | — | 2026-12-11 |
| A | [OpenMinds $300 balance](https://openminds.one) | API balance grant | $300 balance per account, API paused Dec 2026, balance retained | $300 | ✉️ | One-time | Global | — | 2026-12-23 |
| A | [OpenRouter free models](https://openrouter.ai/models?max_price=0) | One API for hundreds of LLMs, incl. ':free' variants | Free ':free' models at 20 RPM and 50 requests/day (1,000/day after ever buying $10 of credit) | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| A | [Qiniu Conatus free tokens](https://www.qiniu.com/ai/free-models/conatus-2026) | Qiniu's 1M-context blended model API (OpenAI/Anthropic compatible) | 100M tokens per day free during the promotion | ≈$100 | 📱 🪪 | One-time | CN | 2026-12-31 | 2026-12-12 |
| A | [Z.ai GLM Flash models](https://z.ai) | Zhipu GLM API (international) with free Flash models | GLM-4.7-Flash (200K ctx), GLM-4.6V-Flash vision, CogView/CogVideoX Flash at $0, no cap | ≈$10/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [China Mobile MoMA 25M tokens](https://ecloud.10086.cn/op-help-center/doc/article/92837) | MoMA model tokens | 25 million tokens, eligibility to confirm on official page | ≈$10 | 📱 | One-time | CN | 2026-12-31 | 2026-12-23 |
| B | [Groq free plan](https://console.groq.com/keys) | Ultra-fast LLM inference API | Free access to gpt-oss-120b/20b, Qwen and Whisper with daily request caps | ≈$5/mo | ✉️ | Evergreen | Global | — | 2026-12-12 |
| B | [Sakana Code $10 credits](https://console.sakana.ai/login) | Sakana API console credits | $10 credits once, first 5000 accounts, valid one month from grant | $10 | ✉️ | One-time | Global | 2027-01-31 | 2026-12-23 |
| B | [Volcengine Ark new-user quota](https://console.volcengine.com/ark) | ByteDance Doubao model API platform | 500K free tokens per model across Doubao Seed models; safe mode stops at the limit | ≈$15 | 📱 | One-time | CN | — | 2026-12-11 |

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
| B | [Bolt.new Free](https://bolt.new) | Chat-to-app full-stack builder in the browser | 1M tokens per month (300K/day cap) on the Free plan | ≈$3/mo | ✉️ | Evergreen | Global | — | 2026-12-11 |
| B | [Kiro Pro first-upgrade trial](https://app.kiro.dev) | AWS's agentic AI IDE | First Free->Pro upgrade: rest of the month free plus 500 trial credits | ≈$40 | ✉️ 💳 | One-time | Global | — | 2026-12-11 |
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
| B | [Gainflow Free credits](https://gainflow.ai/monitors) | Website and API monitoring | 1000 free credits per month, no card | ≈$5/mo | ✉️ | Evergreen | Global | — | 2026-12-23 |
| B | [Replit Pro 2 months free](https://replit.com/holiday-promo-2026) | Replit Pro subscription | 2 months Pro free, no card, company-domain email required | ≈$40 | ✉️ | One-time | Global | 2026-12-31 | 2026-12-23 |

### Hackathon & event credits

_Perks for joining online hackathons and events: licences, API credits, swag._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [Cloud9 x JetBrains hackathon codes](https://cloud9.devpost.com) | Online hackathon; every registrant gets JetBrains licences | 1 All Products Pack code + 1 AI Ultimate code (2 months each) per registrant, while supplies last | ≈$120 | ✉️ | One-time | Global | 2027-01-12 | 2026-12-11 |

### Search & data

_Embeddings, reranking, web search and scraping APIs for retrieval and data work._

| Tier | Product | What it is | You get | Value | Needs | Cadence | Region | Ends | Verified |
|---|---|---|---|---|---|---|---|---|---|
| A | [Keenable Search API Free](https://app.keenable.ai/signup) | Web search API | 100000 free requests per month with API key, no card | ≈$20/mo | ✉️ | Evergreen | Global | — | 2026-12-23 |
| A | [Voyage AI free tokens](https://dash.voyageai.com) | Top-ranked embedding and rerank models | First 200M tokens free per model (voyage-4 family, code, rerank, multimodal) | ≈$100 | ✉️ | One-time | Global | — | 2026-12-11 |

Legend: ✉️ email · 📱 phone · 💳 card · 🪪 real-name ID · 🐙 GitHub · G Google account · 🖥️ desktop app · 📝 reviewed application · ⚠️ site forbids automation (SOP only). ≈ = FreeAll estimate. Generated by `freeall catalog readme`.
<!-- CATALOG:END -->

Values marked ≈ are FreeAll estimates. Offers change, so check `verified` and the official source before you rely on one.

## Privacy

Credentials stay in your OS keyring and browser sessions in local profiles. The report is a local file with no external
requests. There is no FreeAll server and nothing is uploaded.

## Architecture

```
catalog/*.yaml ─┐            ┌─ adapters/<channel>.py  claim() · checkin() · balance()
sop/*.md ───────┼─ freeall ──┼─ core/  scheduler · retry · state · human gate · keyring store
                │   CLI/MCP  └─ report/ Jinja2 → single-file HTML
                └─ CI: schema validation, daily link-check, README table regeneration
```

Adapters are deliberately small. Browser adapters use Playwright with a per-channel persistent profile and best-effort
selectors; each declares `selectors_verified`, and until a maintainer confirms it against the live site, results carry an
`unverified_selectors` flag. API adapters use `httpx` and the vendor's official endpoints. The README images are rebuilt
from demo data with `python tools/readme_assets.py`.

## Contributing

New offers are very welcome if they clear the bar: **high value, official, public**. Read [CONTRIBUTING.md](CONTRIBUTING.md),
use the *New offer* issue template, or send a PR with one YAML file plus its SOP. `freeall catalog validate` must pass.

## Star history

[![Star History Chart](https://api.star-history.com/svg?repos=gjx55067hhh/FreeAll&type=Date&theme=dark)](https://star-history.com/#gjx55067hhh/FreeAll&Date)

## Disclaimer

FreeAll is not affiliated with any vendor listed. Offers are summarized from public pages and can change without notice; the
vendor's terms always win. You are responsible for your own accounts and for following each service's terms.

MIT © FreeAll contributors
