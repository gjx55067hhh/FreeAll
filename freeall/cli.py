"""`freeall` command line. Designed to be driven by an AI agent (use --json) or a human (interactive)."""

from __future__ import annotations

import contextlib
import json
import sys
import webbrowser
from pathlib import Path

import typer
import yaml

from . import __version__, paths, report
from . import catalog as cat
from .core import clock, runner, scheduler
from .core import config as cfgmod
from .core import external as ext
from .core import state as st
from .core.human import HumanGate

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode=None,
    help="FreeAll: claim, check in and track the world's high-value official free offers.",
)
catalog_app = typer.Typer(help="Catalog maintenance (validate, README table, link-check).")
secret_app = typer.Typer(help="Local credential store (OS keyring). Secrets never leave this machine.")
settings_app = typer.Typer(help="Apply settings exported from the report.")
app.add_typer(catalog_app, name="catalog")
app.add_typer(secret_app, name="secret")
app.add_typer(settings_app, name="settings")

EXIT_NEEDS_INPUT = 2
EXIT_NEEDS_HUMAN = 3


def _out(obj, as_json: bool, text: str | None = None) -> None:
    if as_json:
        typer.echo(json.dumps(obj, ensure_ascii=False, indent=2, default=str))
    elif text is not None:
        typer.echo(text)


def _interactive(flag: bool | None) -> bool:
    return sys.stdin.isatty() if flag is None else flag


def _csv(v: str | None) -> list[str]:
    return [x.strip() for x in (v or "").split(",") if x.strip()]


@app.callback(invoke_without_command=True)
def _main(version: bool = typer.Option(False, "--version", help="Show version.")) -> None:
    if version:
        typer.echo(__version__)
        raise typer.Exit()


# ---------------------------------------------------------------- init
@app.command()
def init(
    email: list[str] = typer.Option(None, "--email", help="Email(s) you sign up with (stored only locally)."),
    region: str | None = typer.Option(None, help="Your country, ISO code (US, CN, JP, DE...)."),
    accept: str | None = typer.Option(None, help="Requirements you accept, comma list: " + ",".join(cat.REQUIREMENTS)),
    min_tier: str = typer.Option("B", help="Lowest tier to include: S, A or B."),
    enable: str | None = typer.Option(None, help="Channels to enable: comma list, 'checkins' (default) or 'all'."),
    timezone: str | None = typer.Option(
        None, "--timezone", help="Your IANA timezone, e.g. Asia/Tokyo (decides 'today')."
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Non-interactive: use flags/defaults, ask nothing."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Set up: emails, region, which requirements you accept. Filters the catalog to what you can take."""
    cfg = cfgmod.load()
    prof = cfg["profile"]
    interactive = not yes and sys.stdin.isatty()
    if not interactive and not yes and region is None and accept is None:
        _out(
            {
                "status": "needs_input",
                "questions": [
                    {"key": "email", "question": "Which email(s) do you sign up with? (kept on this machine only)"},
                    {"key": "region", "question": "Which country are you in? (ISO code, e.g. US, CN, JP)"},
                    {
                        "key": "accept",
                        "question": "Which can you provide? email, github, google, phone, card, id, desktop-app, application",
                        "default": "email,github,google",
                    },
                ],
                "then": "freeall init --yes --email X --region XX --accept email,github,google",
            },
            True,
        )
        raise typer.Exit(EXIT_NEEDS_INPUT)
    if interactive:
        typer.echo("FreeAll setup — everything you enter stays in " + str(cfgmod.path()))
        email = email or _csv(
            typer.prompt("Email(s) you sign up with (comma separated, optional)", default="", show_default=False)
        )
        region = region or typer.prompt("Your country (ISO code, e.g. US, CN, JP)", default=prof.get("region") or "US")
        typer.echo("Phone, card and real-name ID steps are always done by you, never automated.")
        accept = accept or typer.prompt(
            "Requirements you accept (" + ",".join(cat.REQUIREMENTS) + ")",
            default=",".join(prof.get("accept") or ["email", "github", "google"]),
        )
    if timezone:
        try:
            cfg["timezone"] = clock.validate_tz(timezone)
        except ValueError as e:
            raise typer.BadParameter(str(e)) from e
    if email:
        prof["emails"] = list(email)
    if region:
        prof["region"] = region.upper()
    if accept:
        bad = set(_csv(accept)) - set(cat.REQUIREMENTS)
        if bad:
            raise typer.BadParameter(f"unknown requirement(s): {', '.join(sorted(bad))}")
        prof["accept"] = _csv(accept)
    prof["min_tier"] = min_tier.upper()
    offers = cat.load()
    elig = cat.eligible(offers, prof["region"], prof["accept"], prof["min_tier"])
    choice = enable or "checkins"
    ids = {o.id for o in elig}
    if choice == "all":
        chosen = ids
    elif choice == "checkins":
        chosen = {o.id for o in elig if o.category == "daily-checkin"}
    else:
        chosen = set(_csv(choice)) & ids
    for cid in chosen:
        cfgmod.channel(cfg, cid)["enabled"] = True
    p = cfgmod.save(cfg)
    by_cat = {c: [o.id for o in elig if o.category == c] for c in cat.CATEGORIES}
    _out(
        {
            "status": "ok",
            "config": str(p),
            "eligible": by_cat,
            "enabled": sorted(chosen),
            "next": ["freeall claim --all", "freeall schedule"],
        },
        as_json,
        f"Saved {p}\nEligible: {len(elig)} of {len(offers)} offers "
        + " · ".join(f"{cat.CATEGORY_LABEL[c][0]} {len(v)}" for c, v in by_cat.items())
        + f"\nEnabled channels: {', '.join(sorted(chosen)) or '-'}\nNext: freeall claim --all, then freeall schedule",
    )


# ---------------------------------------------------------------- list / show
@app.command("list")
def list_cmd(
    category: str | None = typer.Option(None, help="one-time | daily-checkin | evergreen"),
    eligible: bool = typer.Option(False, "--eligible", help="Only offers your config makes you eligible for."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """List catalog offers."""
    offers = [o for o in cat.load() if not o.is_expired()]
    if eligible:
        prof = cfgmod.load()["profile"]
        offers = cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))
    if category:
        offers = [o for o in offers if o.category == category]
    rows = [
        {
            "id": o.id,
            "name": o.name,
            "category": o.category,
            "tier": o.tier,
            "value": o.value_label(),
            "requirements": o.requirements,
            "expires": o.expires,
            "url": o.data.get("claim_url") or o.url,
            "what": o.what,
        }
        for o in offers
    ]
    text = "\n".join(
        f"{r['tier']}  {r['id']:<26} {r['value']:<10} {','.join(r['requirements']):<22} {r['what']}" for r in rows
    )
    _out(rows, as_json, text or "(no offers)")


@app.command()
def show(offer_id: str, as_json: bool = typer.Option(False, "--json")) -> None:
    """Show one offer and its SOP."""
    o = cat.get(offer_id)
    sop = paths.sop_dir() / f"{o.id}.md"
    sop_text = sop.read_text(encoding="utf-8") if sop.exists() else ""
    _out(
        {**o.data, "sop": sop_text},
        as_json,
        yaml.safe_dump(o.data, sort_keys=False, allow_unicode=True) + "\n" + sop_text,
    )


# ---------------------------------------------------------------- claim / login / checkin / balance
def _print_results(results: list[dict], as_json: bool, quiet: bool = False) -> int:
    code = 0
    for r in results:
        if r.get("status") == "needs_human":
            code = EXIT_NEEDS_HUMAN
    if as_json:
        _out(results, True)
    elif not quiet or any(r["status"] not in {"skipped", "ok", "already"} for r in results):
        for r in results:
            gained = f" +{r['gained']:g} {r.get('unit', '')}" if r.get("gained") else ""
            flag = " [selectors unverified]" if r.get("unverified_selectors") else ""
            typer.echo(f"{r['status']:<13} {r['channel']:<24}{gained} {r.get('message', '')}{flag}")
    return code


@app.command()
def claim(
    offers: list[str] = typer.Argument(None, help="Offer ids. Omit with --all."),
    all_: bool = typer.Option(False, "--all", help="All eligible offers not claimed yet."),
    interactive: bool | None = typer.Option(
        None, "--interactive/--non-interactive", help="Pause for human steps (default: when run in a terminal)."
    ),
    dry_run: bool = typer.Option(False, "--dry-run"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Follow each offer's SOP. Automates email-only steps; pauses for phone, card, ID, captcha, OAuth."""
    cfg = cfgmod.load()
    state = st.load()
    if all_:
        prof = cfg["profile"]
        done = set(state.get("channels", {}))
        targets = [
            o
            for o in cat.eligible(cat.load(), prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))
            if o.id not in done
        ]
    else:
        if not offers:
            raise typer.BadParameter("give offer ids or --all")
        targets = [cat.get(i) for i in offers]
    human = HumanGate(_interactive(interactive))
    results = []
    for o in targets:
        res = runner.run_action("claim", o, cfg, state, human, dry_run=dry_run, headless=False)
        sop = paths.sop_dir() / f"{o.id}.md"
        res["sop"] = str(sop) if sop.exists() else None
        res["requirements"] = o.requirements
        human_steps = sorted(set(o.requirements) & {"phone", "card", "id"})
        if human_steps:
            res["human_steps"] = human_steps
        results.append(res)
        if res["status"] in {"ok", "reminder"} and o.category == "daily-checkin":
            cfgmod.channel(cfg, o.id)["enabled"] = True
    if not dry_run:
        st.save(state)
        cfgmod.save(cfg)
    raise typer.Exit(_print_results(results, as_json))


@app.command()
def login(offer_id: str) -> None:
    """Open a browser window and sign in yourself; the session is kept in a local profile."""
    cfg, state = cfgmod.load(), st.load()
    r = runner.run_action("login", cat.get(offer_id), cfg, state, HumanGate(True), headless=False)
    st.save(state)
    raise typer.Exit(_print_results([r], False))


@app.command()
def checkin(
    channels: list[str] = typer.Argument(None, help="Channel ids (default: all enabled check-in channels)."),
    due: bool = typer.Option(False, "--due", help="Only channels that are due now (what the scheduler runs)."),
    dry_run: bool = typer.Option(False, "--dry-run"),
    quiet: bool = typer.Option(False, "--quiet", help="Print only problems."),
    as_json: bool = typer.Option(False, "--json"),
    report_after: bool = typer.Option(True, "--report/--no-report", help="Regenerate today's report afterwards."),
) -> None:
    """Run daily check-ins with retry/backoff; flags expired logins."""
    cfg = cfgmod.load()
    results = runner.checkin(channels or None, cfg, HumanGate(False), due_only=due, dry_run=dry_run)
    if report_after and not dry_run:
        report.write(report.build_context(cfg, st.load()))
    raise typer.Exit(_print_results(results, as_json, quiet))


@app.command()
def balance(channels: list[str] = typer.Argument(None), as_json: bool = typer.Option(False, "--json")) -> None:
    """Read balances where the channel supports it."""
    cfg, state = cfgmod.load(), st.load()
    ids = channels or cfgmod.enabled_channels(cfg)
    results = [runner.run_action("balance", cat.get(i), cfg, state, HumanGate(False)) for i in ids]
    st.save(state)
    raise typer.Exit(_print_results(results, as_json))


# ---------------------------------------------------------------- external agents: plan / record / track / import
def _offer_or_exit(offer_id: str, as_json: bool) -> cat.Offer:
    try:
        return cat.get(offer_id)
    except KeyError as e:
        _out({"status": "error", "message": str(e.args[0])}, True) if as_json else typer.echo(str(e.args[0]), err=True)
        raise typer.Exit(1) from e


def _fail(msg: str, as_json: bool) -> None:
    if as_json:
        _out({"status": "error", "message": msg}, True)
    else:
        typer.echo(msg, err=True)
    raise typer.Exit(1)


@app.command()
def plan(
    respect_time: bool = typer.Option(False, "--respect-time", help="Only channels whose scheduled time has passed."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Today's check-in work list for an agent that does the check-ins itself (see `freeall record`)."""
    out = ext.plan(cfgmod.load(), st.load(), any_time=not respect_time)
    text = "\n".join(
        f"{'DUE ' if c['due'] else '    '}{c['id']:<14} {c['reason']:<34} {c['account'] or '-':<24} {c['url']}"
        for c in out["channels"]
    )
    _out(out, as_json, text or "(no check-in channels enabled; run `freeall track <id>` or `freeall init`)")


@app.command()
def record(
    offer_id: str = typer.Argument(..., help="Offer id from the catalog (or your local catalog)."),
    status: str = typer.Option(..., "--status", help="ok | already | failed | needs_user | login_expired | reminder"),
    action: str = typer.Option("checkin", "--action", help="checkin | claim | balance"),
    gained: str | None = typer.Option(None, "--gained", help="Amount gained by this action."),
    balance: str | None = typer.Option(None, "--balance", help="Balance after the action."),
    unit: str | None = typer.Option(None, "--unit", help="credits, USD, tokens/day ..."),
    streak: int | None = typer.Option(None, "--streak"),
    next_eligible: str | None = typer.Option(None, "--next-eligible", help="ISO time the next claim opens."),
    expires: str | None = typer.Option(None, "--expires", help="When the balance or offer expires (YYYY-MM-DD)."),
    note: str | None = typer.Option(None, "--note", help="What happened, in a sentence. Never a secret."),
    at: str | None = typer.Option(None, "--at", help="ISO time it happened (default: now)."),
    via: str = typer.Option("agent", "--via", help="Who did it: agent | human | adapter."),
    report_after: bool = typer.Option(False, "--report/--no-report", help="Regenerate today's report afterwards."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Record a claim / check-in / balance that an agent or the user did outside FreeAll's own browser."""
    o = _offer_or_exit(offer_id, as_json)
    state = st.load()
    try:
        res = ext.record(
            state,
            o,
            status,
            action=action,
            gained=gained,
            balance=balance,
            unit=unit,
            streak=streak,
            next_eligible=next_eligible,
            expires=expires,
            note=note,
            at=at,
            via=via,
        )
    except ValueError as e:
        _fail(str(e), as_json)
    st.save(state)
    if report_after:
        report.write(report.build_context(cfgmod.load(), state))
    _out(res, as_json, f"recorded {res['channel']} {res['action']}: {res['status']}")


@app.command()
def track(
    offer_id: str = typer.Argument(..., help="Offer id from the catalog (or your local catalog)."),
    account: str | None = typer.Option(None, "--account", help="Which of YOUR accounts holds it (email/handle)."),
    where: str | None = typer.Option(None, "--where", help="URL where you use it (console, dashboard)."),
    credential_ref: str | None = typer.Option(
        None, "--credential-ref", help="Password-manager item id/name. Never the secret."
    ),
    account_status: str | None = typer.Option(
        None, "--account-status", help="active | pending | needs_user | blocked | expired | closed"
    ),
    claimed: str | None = typer.Option(None, "--claimed", help="Date you claimed it (YYYY-MM-DD)."),
    expires: str | None = typer.Option(None, "--expires", help="When it runs out (YYYY-MM-DD) or a short phrase."),
    balance: str | None = typer.Option(None, "--balance"),
    unit: str | None = typer.Option(None, "--unit"),
    note: str | None = typer.Option(None, "--note", help="What it is for / what is left to do. Never a secret."),
    enable: bool | None = typer.Option(
        None, "--enable/--disable", help="Include in daily check-ins (default: on for check-in offers)."
    ),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Keep the facts about an offer you hold: account, where to use it, status, expiry, balance."""
    o = _offer_or_exit(offer_id, as_json)
    cfg, state = cfgmod.load(), st.load()
    try:
        res = ext.track(
            state,
            cfg,
            o,
            enable=enable,
            account=account,
            where=where,
            credential_ref=credential_ref,
            account_status=account_status,
            claimed=claimed,
            expires=expires,
            balance=balance,
            unit=unit,
            note=note,
        )
    except ValueError as e:
        _fail(str(e), as_json)
    st.save(state)
    cfgmod.save(cfg)
    _out(res, as_json, f"tracking {o.id}: {res.get('account_status')}")


@app.command("import")
def import_cmd(
    source: str = typer.Argument("-", help="JSON file with {accounts: [...], results: [...]}, or - for stdin."),
    report_after: bool = typer.Option(True, "--report/--no-report", help="Regenerate today's report afterwards."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Apply many `track` and `record` rows at once (all-or-nothing)."""
    raw = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    cfg, state = cfgmod.load(), st.load()
    try:
        res = ext.import_payload(state, cfg, json.loads(raw))
    except (ValueError, TypeError) as e:
        _fail(str(e), as_json)
    st.save(state)
    cfgmod.save(cfg)
    if report_after:
        report.write(report.build_context(cfg, state))
    _out(
        {"status": "ok", "tracked": res["tracked"], "recorded": len(res["recorded"])},
        as_json,
        f"tracked {len(res['tracked'])}, recorded {len(res['recorded'])}",
    )


@app.command()
def accounts(as_json: bool = typer.Option(False, "--json")) -> None:
    """Everything you hold, one row per offer: account, status, balance, expiry, where to use it."""
    offers = {o.id: o for o in cat.load()}
    state = st.load()
    rows = []
    for cid, ch in sorted(state.get("channels", {}).items()):
        o = offers.get(cid)
        rows.append(
            {
                "id": cid,
                "name": o.name if o else cid,
                "category": o.category if o else None,
                "account": ch.get("account"),
                "account_status": ch.get("account_status"),
                "balance": ch.get("balance"),
                "unit": ch.get("unit"),
                "as_of": ch.get("as_of"),
                "expires": ch.get("expires") or (o.expires if o else None),
                "where": ch.get("where") or (o.url if o else None),
                "last_ok": ch.get("last_ok"),
                "note": ch.get("note"),
            }
        )
    text = "\n".join(
        f"{r['id']:<26} {r['account_status'] or '-':<10} {r['account'] or '-':<24} "
        f"{'' if r['balance'] is None else r['balance']} {r['unit'] or ''}"
        for r in rows
    )
    _out(rows, as_json, text or "(nothing tracked yet)")


# ---------------------------------------------------------------- schedule
@app.command()
def schedule(
    time: str | None = typer.Option(None, "--time", help="Daily check-in time HH:MM (local). Default 09:10."),
    channel: list[str] = typer.Option(None, "--channel", help="Per-channel time, e.g. dreamina=14:10 (repeatable)."),
    catch_up: bool = typer.Option(True, "--catch-up/--no-catch-up", help="Hourly catch-up for cooldowns and retries."),
    kind: str | None = typer.Option(None, help="cron | launchd | schtasks (auto-detected)."),
    print_only: bool = typer.Option(False, "--print", help="Show the entry without installing it."),
    uninstall: bool = typer.Option(False, "--uninstall"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Accept the default time without asking."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Install the daily check-in in cron / launchd / Task Scheduler. Asks you for the time first."""
    cfg = cfgmod.load()
    if uninstall:
        msg = scheduler.uninstall(kind or cfg["schedule"].get("installed"))
        cfg["schedule"]["installed"] = None
        cfgmod.save(cfg)
        return _out({"status": "ok", "message": msg}, as_json, msg)
    current = cfg["schedule"].get("time") or cfgmod.DEFAULT_TIME
    if time is None:
        if yes:
            time = current
        elif sys.stdin.isatty():
            time = typer.prompt(
                f"What time should the daily check-in run? (local time, HH:MM) default {current}, OK?", default=current
            )
        else:
            _out(
                {
                    "status": "needs_input",
                    "question": f"What time should the daily check-in run? Default {current} — OK?",
                    "default": current,
                    "then": "freeall schedule --time HH:MM   (or --yes for the default)",
                },
                True,
            )
            raise typer.Exit(EXIT_NEEDS_INPUT)
    cfg["schedule"]["time"] = cfgmod.validate_time(time)
    cfg["schedule"]["catch_up"] = catch_up
    for spec in channel or []:
        cid, _, hhmm = spec.partition("=")
        cfgmod.channel(cfg, cid.strip())["time"] = cfgmod.validate_time(hhmm)
    k = kind or scheduler.detect()
    if print_only:
        cfgmod.save(cfg)
        return _out(
            {"status": "ok", "kind": k, "entry": scheduler.install(cfg, k, dry_run=True)},
            as_json,
            scheduler.install(cfg, k, dry_run=True),
        )
    msg = scheduler.install(cfg, k)
    cfg["schedule"]["installed"] = k
    cfgmod.save(cfg)
    per = {c: v["time"] for c, v in cfg.get("channels", {}).items() if v.get("time")}
    _out(
        {"status": "ok", "kind": k, "time": cfg["schedule"]["time"], "per_channel": per, "message": msg},
        as_json,
        f"Installed: {msg}"
        + (f"\nPer-channel times: {per}" if per else "")
        + "\nChange it any time: freeall schedule --time HH:MM, or the Settings panel in `freeall serve`.",
    )


# ---------------------------------------------------------------- report / serve / settings
@app.command("report")
def report_cmd(
    out: Path | None = typer.Option(
        None, "--out", help="Output HTML file, or a directory (gets report-<date>.html + latest.html)."
    ),
    png: Path | None = typer.Option(None, "--png", help="Also save a full-page PNG (needs Playwright)."),
    lang: str | None = typer.Option(None, "--lang", help="Default language of the page: en | zh (viewer can switch)."),
    demo: bool = typer.Option(False, "--demo", help="Render with fake demo data."),
    open_: bool = typer.Option(False, "--open", help="Open in the browser."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Generate today's HTML report (single self-contained file)."""
    if demo:
        cfg, state = report.demo()
        ctx = report.build_context(cfg, state, now=report.DEMO_NOW)
    else:
        cfg, state = cfgmod.load(), st.load()
        ctx = report.build_context(cfg, state)
    if lang:
        if lang not in {"en", "zh"}:
            raise typer.BadParameter("--lang must be en or zh")
        ctx["lang"] = lang
    p = report.write(ctx, out)
    shot = None
    if png is not None:
        try:
            shot = str(report.screenshot(p, png))
        except Exception as e:  # the HTML is still the deliverable
            shot = "error: " + (str(e).strip().splitlines() or ["unknown"])[0]
    if open_:
        webbrowser.open(p.resolve().as_uri())
    _out(
        {
            "status": "ok",
            "path": str(p),
            "png": shot,
            "summary": ctx["summary"],
            "todo": {
                "needs_human": ctx["human"],
                "use_soon": [{"id": u["id"], "days": u["days"], "expires": u["expires"]} for u in ctx["use_soon"]],
                "expiring": ctx["expiring"],
                "new": [n["id"] for n in ctx["new"]],
            },
        },
        as_json,
        str(p),
    )


@app.command()
def serve(port: int = typer.Option(8765), open_: bool = typer.Option(True, "--open/--no-open")) -> None:
    """Serve the live report on 127.0.0.1 so the Settings panel can save changes."""
    from .serve import serve as make

    httpd = make(port)
    url = f"http://127.0.0.1:{port}/"
    typer.echo(f"FreeAll report at {url}  (Ctrl-C to stop; local only)")
    if open_:
        webbrowser.open(url)
    with contextlib.suppress(KeyboardInterrupt):
        httpd.serve_forever()


@settings_app.command("apply")
def settings_apply(
    source: str = typer.Argument("-", help="YAML/JSON file exported from the report, or - for stdin."),
) -> None:
    raw = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    payload = yaml.safe_load(raw) or {}
    flat = {
        "time": (payload.get("schedule") or {}).get("time", payload.get("time")),
        "channels": payload.get("channels") or {},
    }
    if not flat["time"]:
        flat.pop("time")
    cfg = cfgmod.apply_settings(cfgmod.load(), flat)
    cfgmod.save(cfg)
    if cfg["schedule"].get("installed"):
        scheduler.install(cfg, cfg["schedule"]["installed"])
    typer.echo("Settings applied.")


# ---------------------------------------------------------------- secrets
@secret_app.command("set")
def secret_set(channel: str, key: str, value: str | None = typer.Option(None, hidden=True)) -> None:
    """Store a secret (e.g. an API key) in the OS keyring."""
    from .core.credentials import CredentialStore

    value = value or typer.prompt(f"{channel} {key}", hide_input=True)
    CredentialStore().set(channel, key, value)
    typer.echo(f"Stored {channel}:{key} locally.")


@secret_app.command("delete")
def secret_delete(channel: str, key: str) -> None:
    from .core.credentials import CredentialStore

    CredentialStore().delete(channel, key)
    typer.echo(f"Deleted {channel}:{key}.")


# ---------------------------------------------------------------- catalog maintenance
@catalog_app.command("validate")
def catalog_validate(
    local: bool = typer.Option(False, "--local", help="Check your own offers in FREEALL_HOME/catalog instead."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    rep = cat.validate(local=local)
    n = len(cat.load(local=False)) if not local else len([o for o in cat.load() if o.local])
    if as_json:
        _out({"offers": n, "errors": rep.errors, "ok": rep.ok}, True)
    else:
        for e in rep.errors:
            typer.echo(e, err=True)
        typer.echo(f"{n} offers, {len(rep.errors)} errors")
    raise typer.Exit(0 if rep.ok else 1)


@catalog_app.command("readme")
def catalog_readme(root: Path = typer.Option(Path("."), help="Repo root containing README.md / README.zh.md.")) -> None:
    offers = cat.load(local=False)
    changed = []
    for name, lang in (("README.md", "en"), ("README.zh.md", "zh")):
        if cat.inject_table(root / name, cat.readme_table(offers, lang)):
            changed.append(name)
    typer.echo("updated: " + (", ".join(changed) or "nothing"))


@catalog_app.command("linkcheck")
def catalog_linkcheck(
    write: bool = typer.Option(True, "--write/--no-write"), as_json: bool = typer.Option(False, "--json")
) -> None:
    from . import linkcheck

    changes = linkcheck.run(write=write)
    _out(
        changes,
        as_json,
        "\n".join(f"{c['id']}: {c['from']} -> {c['to']} ({c['reason']})" for c in changes) or "no changes",
    )


@app.command()
def mcp() -> None:
    """Run the MCP server on stdio (for Claude Desktop, Cursor, etc.)."""
    from .mcp.server import main

    main()


if __name__ == "__main__":
    app()
