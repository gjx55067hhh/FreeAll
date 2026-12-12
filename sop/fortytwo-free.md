# Fortytwo free tier — SOP

> OpenAI-compatible LLM API with free :free models · **Free tier on :free models: 3M input + 1M output tokens per day, 10 RPM / 250 requests per hour, no card**

- Category: `evergreen` · Tier: **A** · Regions: global
- Needs: email
- Claim: https://platform.fortytwo.network
- Official source: https://docs.fortytwo.network/docs/limits (verified 2026-12-12)
- Automation: `unknown`

## Steps

1. Sign up at https://platform.fortytwo.network with your email (sign-in is by emailed access link).
2. Create an API key on the platform and keep it in your password manager (`freeall secret set fortytwo-free api_key` if you want FreeAll to hold it locally).
3. Call any model whose id ends in `:free` at `https://api.fortytwo.network/v1` (OpenAI-compatible).
4. Limits are rolling (last 60 min / 24 h) and shared by all keys; over a limit you get `429` with `Retry-After`.

## Watch out

- Rolling windows (last 60 min / 24 h), shared by all keys. Free prompts may be used to improve the service.

## Red lines

- One person, one account. No second accounts, borrowed or virtual identities.
- Never bypass captchas, risk controls or KYC. Phone, card and ID are entered by you.
- If this page is out of date, open an *Offer broken* issue.
