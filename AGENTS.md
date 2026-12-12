# AGENTS.md: running FreeAll for your user

You are an AI agent (Claude Code, Cursor, Codex, a hosted browser agent, …) and your user has asked you to "run FreeAll".
Follow this end to end. Use `--json` on every command and act on its output.

## 0. Ground rules you must follow

- **Official public offers only. One person, one account.** Never create a second account for the same
  person, and never use borrowed, virtual or made-up identities.
- **Never bypass captchas, risk controls, KYC or rate limits.**
- **The human does phone, card, ID, captcha and OAuth approval. Always.** When a command returns
  `needs_human` (exit code `3`), tell your user exactly which step is theirs, wait until they say it's done,
  then re-run the same command. Never ask the user to type a card number or ID into chat.
- **Respect `tos: forbidden`.** For those channels FreeAll only returns a `reminder`. Pass the link to your
  user. Don't drive the site yourself through another tool.
- Everything stays on the user's machine. Don't copy `~/.freeall` anywhere.

## 1. Install

```bash
pip install "freeall[browser]" && playwright install chromium
# from a clone: pip install -e ".[browser]"
freeall --version
```

## 2. Set up (ask the user, then pass the answers as flags)

Ask your user these in one message:
1. *"Which email(s) do you use to sign up for things?"* (stored only on this machine)
2. *"Which country are you in?"*
3. *"Besides email, which of these are you OK providing yourself: GitHub login, Google login, phone number, card verification, real-name ID?"*

```bash
freeall init --yes --email you@example.com --region US --accept email,github,google,phone --json
```

The output lists the eligible offers by category and which check-in channels are now enabled.

## 3. Claim

```bash
freeall list --eligible --json          # show the user the S/A offers first
freeall claim --all --json              # or: freeall claim <id> --json
```

For each result:
- `ok`: done. Daily check-in channels are enabled automatically.
- `reminder`: the user does it by hand. Give them the URL and the SOP (`freeall show <id>`).
- `needs_human`: relay `message` and `human_steps` (phone / card / id / captcha / oauth / login), wait, then re-run.
- `failed`: retry once. If it fails again, report it and suggest an *Offer broken* issue.

The first time a browser channel runs, have the user run `freeall login <id>` and sign in themselves in the window that opens.

## 4. Schedule the daily check-in: ask for the time first

Ask: **"What time should I run your daily check-in? The default is 09:10. Is that OK?"**
Then:

```bash
freeall schedule --time 09:10 --json            # their answer
# optional per-channel times, e.g. a channel with a 24 h cooldown:
freeall schedule --time 09:10 --channel dreamina=14:10 --json
```

If you run `freeall schedule --json` with no `--time` and no terminal, it returns `needs_input` (exit `2`)
with the question to ask. The user can change the time later with `freeall serve` (Settings panel) or by
telling you.

## 5. Daily loop and report

The scheduler runs `freeall checkin --due` on its own. When the user asks "how did today go?":

```bash
freeall report --json        # path + summary + to-dos
```

Give a short summary: check-ins done, credits gained, anything that needs them (expired logins, human
steps), offers expiring soon and new offers they're eligible for. Offer to open the HTML report.

If a channel reports `login_expired`, ask the user to run `freeall login <id>`, or run it yourself if you
can show them the window. Never try to get around a login.

## 5b. Agents with their own browser (no Playwright)

If you can browse yourself (a hosted browser agent, computer use), skip FreeAll's adapters and keep the books
with FreeAll instead. Each day:

```bash
freeall plan --json                 # channels[].due, url, account, manual_click, human_only, notes
```

For every channel with `due: true`:
- `human_only: true` (site forbids automation): remind your user with the URL. When they say it's done, run
  `freeall record <id> --status ok --via human`.
- otherwise sign in with the listed `account` only, claim, read the balance, then
  `freeall record <id> --status ok|already|failed|needs_user --gained N --balance N --unit credits --streak N --note "..."`.
  Use `needs_user` for any phone, card, ID, captcha or approval step and say what is needed in `--note`.

Keep account facts current with `freeall track <id> --account … --account-status active|pending|needs_user|blocked|expired --expires YYYY-MM-DD --balance N --where URL`.
Batch many rows with `freeall import file.json` (`{"accounts": [...], "results": [...]}`). Never pass a secret
value: FreeAll refuses keys, tokens, passwords and redeem codes; pass `--credential-ref` with a password-manager
reference instead. Then `freeall report --out DIR --png DIR/today.png --json` and summarize it for your user.

## 6. MCP alternative

If your client speaks MCP, register `{"command": "freeall-mcp"}` and use the `list_offers`, `claim`,
`checkin`, `plan`, `record`, `track` and `report` tools. They follow the same rules.

## Exit codes

`0` ok · `1` error · `2` needs an answer from the user (`needs_input`) · `3` needs a human step (`needs_human`).
