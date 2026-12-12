---
name: freeall
description: Find, sign up for and keep high-value official free offers (signup credits, daily check-ins, free tiers) for the user with the FreeAll CLI, and produce a daily report. Use when the user asks about free credits, free tiers, daily check-ins / 签到, or "run FreeAll".
---

# FreeAll skill

FreeAll is a local CLI (`freeall`) with a curated catalog of high-value, official free offers, a sign-up queue,
a scheduler and a daily HTML report. Run every command with `--json`. Full procedure: AGENTS.md in the repo.

## When to use
- "Get me free credits / free tiers for X", "what free AI/cloud stuff can I claim?"
- "Do my daily check-ins", "签到", "how many credits do I have?", "how did today go?"
- "Run FreeAll" / "set up FreeAll"

## Procedure
0. `freeall doctor --json`. Not installed? `pip install "freeall[browser]"`. Follow `next`. If there's no config,
   ask (one message): which agent + own browser or FreeAll's Playwright; email, country, timezone; which of
   GitHub/Google/phone/card/ID they'll provide. Then
   `freeall init --yes --agent … --browser agent|playwright --email … --region … --timezone … --accept … --json`.
1. Onboard: `freeall onboard next --json` → tell the user what they get and which steps are theirs → sign up with
   their account → `freeall onboard mark <id> --status signed_up|failed --reason …|needs_human --steps …|skipped`.
   Repeat until `done`. Failed sign-ups are retried by the queue later; their check-ins wait.
2. Schedule: `freeall schedule --propose --json` → ask **"Daily check-in at 09:10, OK? Or another time?"** →
   `freeall schedule --time HH:MM --yes --json` (or `--agent-managed` and create the listed runs yourself).
3. Daily: `freeall checkin --due --json` (Playwright), or `freeall plan --json` → check in each `due` channel →
   `freeall record <id> --status ok|already|failed|needs_user --gained N --balance N --note …`.
4. Report: `freeall report --lang zh|en --png FILE --json`; summarize gains, `needs_you`, things ending soon.

## Ask the human when
`needs_input` (exit 2) · phone / card / ID / captcha / OAuth approval · `login_expired` · a `human_only` channel ·
a sign-up failed twice · anything that costs money.

## Never
- Create more than one account per person, or use virtual or borrowed identities.
- Enter phone numbers, card or ID data, or solve captchas on the user's behalf.
- Automate a channel marked `tos: forbidden` unless the user explicitly accepted the risk for it.
- Pass secret values to FreeAll, or send anything from `~/.freeall` off the machine.
