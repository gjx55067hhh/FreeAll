# AGENTS.md: running FreeAll for your user

You are an AI agent (Claude Code, Codex, Cursor, Gemini CLI, a hosted browser agent, any MCP client) and your user
asked you to "run FreeAll". Follow this end to end. Use `--json` on every command and act on its output.
The flow is always: **0 doctor/init → 1 onboard → 2 schedule → 3 daily check-in + report.**

## Ground rules you must follow

- **Official public offers only. One person, one account.** Never create a second account for the same person,
  and never use borrowed, virtual or made-up identities.
- **Never bypass captchas, risk controls, KYC or rate limits.**
- **The human does phone, card, ID, captcha and OAuth approval. Always.** When a step needs one of these, tell
  your user exactly what is theirs, wait until they say it's done, then continue. Never ask them to type a card
  number or ID into chat.
- **Respect `tos: forbidden`** (`human_only: true` in `plan`). Remind the user with the link; don't click it yourself
  unless the user has explicitly accepted that risk for that site.
- **Never pass secret values to FreeAll** (keys, tokens, passwords, redeem codes). It refuses them; use
  `--credential-ref "<password-manager item>"` instead. Everything stays on the user's machine.

Exit codes: `0` ok · `1` error · `2` `needs_input`: ask the user the `question`, then run `then` (or
`usage_error`: your command line was wrong, read `message` and fix it yourself) · `3` `needs_human`: the user must do a step.
With `--json`, every outcome is JSON on stdout, errors included: `{"status": "error", "error": "bad_config" | "bad_state" |
"unknown_offer" | "invalid" | "internal", "message": "...", "hint": "..."}`. Relay `message` + `hint` for `bad_config` /
`bad_state` (the user's files need fixing); never edit `state.json` by hand to make an error go away.

## 0. Doctor and setup

```bash
pip install "freeall[browser]"                 # from a clone: pip install -e ".[browser]"
freeall doctor --json                          # checks + ordered steps; follow `next`
```

Ask your user, in one message (doctor's `ask_user` fields carry the wording):
1. *Which agent are you using, and should I use my own browser or FreeAll's local Playwright browser?*
2. *Which email do you sign up with, which country and timezone are you in?*
3. *Besides email, which can you provide yourself: GitHub login, Google login, phone, card verification, real-name ID?*

```bash
freeall init --yes --agent claude-code --browser agent \
  --email you@example.com --region US --timezone America/New_York --accept email,github,google --json
freeall doctor --json                          # re-check; fix anything with "required": true and "ok": false
```

`--browser playwright` needs `python -m playwright install chromium` (doctor says so). `--browser agent` means you
do the clicking and FreeAll keeps the books. `doctor --agent <name>` also returns `mcp_setup` (optional).

## 1. Onboard: sign up, one offer at a time

```bash
freeall onboard next --json      # offer: what you get, value, requirements, human_steps, region, cadence, url, sop
```

Show the user the offer (name, what they get, what it needs). If `human_steps` is not empty, say which steps are
theirs before you start. Then sign up with **their** account only and report the outcome:

```bash
freeall onboard mark <id> --status signed_up --account you@example.com --json
freeall onboard mark <id> --status failed --reason "Verification email never arrived" --json
freeall onboard mark <id> --status needs_human --steps phone,card --reason "Verify phone in settings" --json
freeall onboard mark <id> --status skipped --json      # the user doesn't want it
```

Repeat `onboard next` until it returns `"status": "done"`. Rules the queue applies for you:
- `failed` needs a reason. It comes back in `next` after 1 day, then 3 days; after 3 failures it waits until the user
  resets it (`--status pending`). Tell the user what failed and why.
- `needs_human` stays in the user's to-do list (and the report's "Needs you") until you mark it `signed_up`.
- A daily check-in channel only becomes due once its sign-up is `signed_up`. Offers you record with `track`
  count as signed up.
- With `--browser playwright`, `freeall claim <id> --json` does the sign-up in FreeAll's browser and writes the same
  states; on exit `3` relay `human_steps`, wait, re-run.

Useful: `freeall onboard list --json` (all states and counts), `freeall list --eligible --json` (the catalog).

## 2. Schedule: propose, ask, install

```bash
freeall schedule --propose --json      # exit 2: proposal + question
```

Ask the `question` (default **"Shall I run your daily check-in every day at 09:10 (your local time)?"**). Then:

```bash
freeall schedule --time 09:10 --yes --json                   # playwright: installs cron / launchd / Task Scheduler
freeall schedule --time 09:10 --agent-managed --json         # agent: you schedule the listed runs yourself
```

Defaults: an hourly catch-up (missed runs while the machine slept, cooldown channels, retries), at most 3 failed
attempts per channel per day. In agent mode the proposal lists the runs to create in your own scheduler: the main
run, a second pass when a cooldown channel opens later (e.g. Dreamina), and a 20:10 sweep.

## 3. Every day

FreeAll's browser (`--browser playwright`): the schedule runs `freeall checkin --due`, which also writes the report.

Your own browser (`--browser agent`), at each scheduled run:

```bash
freeall plan --json        # channels[]: id, due, reason, url, account, credential_ref, human_only, manual_click, notes
```

For every channel with `due: true`: sign in with the listed `account` only, claim, read the balance, then

```bash
freeall record <id> --status ok|already|failed|needs_user|login_expired --gained N --balance N --unit credits \
  --streak N --note "what happened" --json
```

`needs_user` for any phone, card, ID, captcha or approval step (say what in `--note`). `human_only` channels: remind
the user; when they say it's done, `record <id> --status ok --via human`. Channels with `due: false` say why in
`reason` (done today, cooldown until …, sign-up failed …, failed 3x today).

Then the report:

```bash
freeall report --out ~/.freeall/reports --lang zh --png ~/.freeall/reports/today.png --json
```

Summarize for the user in a few lines: check-ins done / total, what was gained, everything in `needs_you`, things in
`todo.use_soon`, and onboarding counts. Offer the HTML (one offline file) or the PNG.

Keep holdings current with `freeall track <id> --account … --account-status active|pending|needs_user|blocked|expired
--expires YYYY-MM-DD --balance N --where URL`. Batch many rows with `freeall import file.json`
(`{"accounts": [...], "results": [...]}`). An offer that isn't in the public catalog (hackathon perk, invite) goes
in `FREEALL_HOME/catalog/<id>.yaml` (same schema; check with `freeall catalog validate --local`).

## When to ask the human

| Situation | Do |
|---|---|
| `needs_input` (exit 2) | Ask the returned question; run the returned `then` with their answer |
| `usage_error` (exit 2) | Your arguments were wrong (bad time, future `--at`/`--date`, missing option): fix and re-run; don't ask the user |
| Phone, card, ID, captcha, OAuth approval, email code you can't read | Ask them to do it; mark `needs_human` / record `needs_user` meanwhile |
| A sign-up failed twice | Tell them the reason; ask whether to keep trying or skip |
| `login_expired` | Ask them to sign in again (or run `freeall login <id>` with them watching) |
| `human_only` channel due | Send the link; record what they report |
| Anything that costs money | Ask first. FreeAll offers are free; a card check is the user's call |

## MCP

Register `{"command": "freeall-mcp"}` (doctor prints the exact command per agent). Tools: `doctor`, `onboard`,
`onboard_mark`, `schedule_propose`, `list_offers`, `claim`, `checkin`, `plan`, `record`, `track`, `report`. Same
rules and states as the CLI.
