# Contributing to FreeAll

Thanks for helping! The catalog is only as good as what goes into it, so the bar is high on purpose.

## Admission bar: high value only

An offer gets in only if **all** of these are true:

1. **Official and public.** It's announced on the vendor's own site, docs or official channel, and anyone eligible can claim it. No leaked codes, referral farming, resellers or "DM me" deals.
2. **High value.** It's worth roughly ≥ $10/month (≥ $50 one-time), **or** it comes from a category-leading product
   and gives real recurring value (≥ ~$3/month, or a one-time grant ≥ ~$10). We skip small, unknown vendors even
   when the numbers look big, and trivial grants from big names.
3. **Claimable by an individual.** No company registration needed. Student-only, invite-only and prize-only items stay out.
4. **Not crypto.** No airdrops, tokens or wallets.

Tiers: **S** ≥ $50/mo or ≥ $200 one-time · **A** ≥ $10/mo or ≥ $50 one-time · **B** category-leading product with real recurring value (≥ $3/mo) or a one-time grant ≥ $10. `freeall catalog validate` checks the tier against `value_usd`; a tier above what the value earns needs a one-line `tier_basis` saying why it is category-defining. For check-in offers, add `unit_value` (USD per credit, with its `basis`) so the report can show a USD equivalent; amounts in different units are never added together.

Every offer also gets a product `group`: `llm-api`, `image-video`, `voice-audio`, `coding` (coding agents & app
builders), `agents` (AI agents & assistants), `cloud` (cloud, compute & hosting), `dev-tools`, `events` (hackathon &
event credits) or `search-data`. The report and README tables are organized by it.

## Red lines (PRs that cross them are closed)

- **One person, one account.** Nothing that relies on multi-accounting or virtual, borrowed or fake identities.
- **No bypassing** captchas, risk controls, KYC, region locks or rate limits.
- **Phone, card, ID and captcha are always done by the human.** Adapters call `ctx.human.wait(...)`. They never type these.
- **Respect the Terms of Service.** If a site forbids automation, set `automation.tos: forbidden`. Its adapter must stay SOP-only (a reminder with a link).
- **No personal data** in the repo: no real emails, names, phone numbers, keys, IPs or screenshots with account details.

## Adding an offer

1. Copy an existing file in `catalog/` to `catalog/<id>.yaml` (lowercase, hyphenated). Fill in every field,
   especially `group`, `requirements`, `regions`, `source_url` (the official page), `verified` (today) and `expires`.
2. Add `sop/<id>.md` with the steps. Mark human-only steps clearly.
3. Run:
   ```bash
   pip install -e ".[dev]"
   freeall catalog validate
   freeall catalog readme      # regenerates the tables in README.md / README.zh.md
   pytest
   ```
4. Open a PR and link the official source. Or just open a **New offer** issue and we'll take it from there.

## Writing an adapter

Adapters live in `freeall/adapters/<channel>.py` and expose `ADAPTER` implementing `claim()`, `checkin()`
and `balance()` (see `base.py`). Most daily check-ins can subclass `BrowserCheckinAdapter` and only declare
URLs and selectors. Set `selectors_verified = True` only after running the adapter against the live site
yourself, and say so in the PR. Prefer official APIs (`httpx`) over browser automation whenever one exists.

## Reporting a broken offer

Use the **Offer broken** issue template. The daily link-check also marks dead or expired items on its own.
