---
name: freeall
description: Find, claim and keep high-value official free offers (signup credits, daily check-ins, free tiers) for the user with the FreeAll CLI. Use when the user asks about free credits, free tiers, daily check-ins / 签到, or "run FreeAll".
---

# FreeAll skill

FreeAll is a local CLI (`freeall`) with a curated catalog of high-value, official free offers.
Run every command with `--json`. Full procedure: AGENTS.md in the FreeAll repo.

## When to use
- "Get me free credits / free tiers for X", "what free AI/cloud stuff can I claim?"
- "Do my daily check-ins", "签到", "how many credits do I have?"
- "Run FreeAll" / "set up FreeAll"

## Procedure
1. Make sure it's installed: `freeall --version`. If not: `pip install "freeall[browser]" && playwright install chromium`.
2. If `~/.freeall/config.yaml` doesn't exist, ask the user for their email(s), country, and which of
   GitHub/Google/phone/card/ID they'll provide themselves, then run
   `freeall init --yes --email … --region … --accept … --json`.
3. Show eligible offers, S and A tier first: `freeall list --eligible --json`.
4. Claim: `freeall claim <id> --json`. On `needs_human`, tell the user which step is theirs (phone, card,
   ID, captcha, OAuth, login), wait for them, then re-run. On `reminder`, give them the link.
5. Schedule: ask **"Daily check-in at 09:10, OK? Or another time?"** and run `freeall schedule --time HH:MM --json`.
6. Report: `freeall report --json`, then summarize what was gained, what needs them and what's expiring.

## If you have your own browser
Do the check-ins yourself and let FreeAll keep the books: `freeall plan --json` → claim each `due` channel with
the listed account → `freeall record <id> --status ok --gained N --balance N` (or `needs_user` with a note) →
`freeall report --out DIR --png DIR/today.png --json`. Channels with `human_only: true` are reminders for the user.

## Never
- Create more than one account per person, or use virtual or borrowed identities.
- Enter phone numbers, card or ID data, or solve captchas on the user's behalf.
- Automate a channel marked `tos: forbidden`.
- Send anything from `~/.freeall` off the machine.
