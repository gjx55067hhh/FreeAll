# Oracle Cloud Always Free — SOP

> Lifetime free cloud VMs, storage and databases · **Ampere A1 ARM 2 OCPU + 12 GB, 2 AMD micro VMs, 200 GB block, 20 GB object storage, 10 TB/mo egress, 2 Autonomous DBs**

- Category: `evergreen` · Tier: **S** · Regions: global
- Needs: email, phone, card
- Claim: https://signup.cloud.oracle.com
- Official source: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm (verified 2026-12-11)
- Automation: `unknown`

## Steps

1. Open https://signup.cloud.oracle.com and pick your home region carefully — Always Free A1 capacity is per region and cannot be moved later.
2. Enter your email and verify it.
3. 📱 **Human step — phone:** enter and verify your own phone number yourself.
4. 💳 **Human step — card:** add your own card yourself (usually a temporary $0–$1 authorization). FreeAll never sees or types card data.
5. After the account is active, create an Ampere A1 instance within the Always Free shape (up to 2 OCPU / 12 GB total). If you see *Out of capacity*, retry later — do not use scripts that hammer the API.
6. Keep instances in use: VMs idle under ~20% CPU/network/memory for 7 days can be reclaimed.

## Watch out

- Idle VMs (<20% use over 7 days) can be reclaimed; 'out of capacity' is common for A1.

## Red lines

- One person, one account. No second accounts, borrowed or virtual identities.
- Never bypass captchas, risk controls or KYC. Phone, card and ID are entered by you.
- If this page is out of date, open an *Offer broken* issue.
