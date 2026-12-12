"""`freeall` command line. Designed to be driven by an AI agent (use --json) or a human (interactive)."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import webbrowser
from pathlib import Path
from typing import Any

import typer
import yaml
from typer.core import TyperGroup

from . import __version__, doctor, paths, report
from . import catalog as cat
from .core import clock, onboarding, runner, scheduler
from .core import config as cfgmod
from .core import external as ext
from .core import state as st
from .core.human import HumanGate
from .errors import FreeAllError

EXIT_NEEDS_INPUT = 2
EXIT_NEEDS_HUMAN = 3


def _click_exc(name: str) -> tuple[type[BaseException], ...]:
    """The click exception class `name`, from click and/or the copy newer typer releases vendor (which then
    don't install click at all)."""
    found: list[type[BaseException]] = []
    mods: list[Any] = []
    with contextlib.suppress(ImportError):
        import click.exceptions as plain  # type: ignore[import-not-found,unused-ignore]

        mods.append(plain)
    with contextlib.suppress(ImportError):
        import typer._click.exceptions as vendored  # type: ignore[import-not-found,unused-ignore]

        mods.append(vendored)
    with contextlib.suppress(ImportError):
        import typer.exceptions as typer_exc  # type: ignore[import-not-found,unused-ignore]

        mods.append(typer_exc)
    for m in mods:
        cls = getattr(m, name, None)
        if isinstance(cls, type) and cls not in found:
            found.append(cls)
    return tuple(found)


_NO_ARGS = _click_exc("NoArgsIsHelpError")
_USAGE = _click_exc("UsageError")
_EXIT = _click_exc("Exit")
_ABORT = _click_exc("Abort")
_CLICK = _click_exc("ClickException")


class _CleanErrors(TyperGroup):
    """Every failure ends as a clean message and a documented exit code, never a traceback.

    With --json anywhere on the command line, the message is JSON on stdout (what an agent reads):
    usage errors -> {"status": "usage_error", ...} exit 2; anything else -> {"status": "error", ...} exit 1.
    Set FREEALL_DEBUG=1 to see the traceback of an unexpected error.
    """

    def main(  # type: ignore[override]
        self,
        args: Any = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        **extra: Any,
    ) -> Any:
        argv = list(sys.argv[1:] if args is None else args)
        as_json = "--json" in argv
        code = 0
        try:
            rv = super().main(
                args=argv, prog_name=prog_name or "freeall", complete_var=complete_var, standalone_mode=False, **extra
            )
            code = rv if isinstance(rv, int) else 0
        except _NO_ARGS as e:
            ctx = getattr(e, "ctx", None)
            typer.echo(ctx.get_help() if ctx else "freeall --help")
            code = 0
        except _USAGE as e:
            code = EXIT_NEEDS_INPUT
            ctx = getattr(e, "ctx", None)
            cmd = ctx.command_path if ctx else "freeall"
            if as_json:
                _emit({"status": "usage_error", "message": e.format_message(), "hint": f"{cmd} --help"})  # type: ignore[attr-defined]
            else:
                e.show()  # type: ignore[attr-defined]
        except _EXIT as e:
            code = int(getattr(e, "exit_code", 0) or 0)
        except _ABORT:
            code = 1
            _report({"status": "error", "error": "aborted", "message": "aborted", "hint": None}, as_json)
        except FreeAllError as e:
            code = 1
            _report(e.to_json(), as_json)
        except _CLICK as e:
            code = int(getattr(e, "exit_code", 1) or 1)
            _report({"status": "error", "error": "error", "message": e.format_message(), "hint": None}, as_json)  # type: ignore[attr-defined]
        except Exception as e:  # noqa: BLE001 - last resort: still no traceback for the user
            if os.environ.get("FREEALL_DEBUG"):
                raise
            code = 1
            msg = f"{type(e).__name__}: {e}"
            _report(
                {
                    "status": "error",
                    "error": "internal",
                    "message": msg,
                    "hint": "This looks like a FreeAll bug. Re-run with FREEALL_DEBUG=1 for details and report it.",
                },
                as_json,
            )
        if standalone_mode:
            sys.exit(code)
        return code


def _emit(obj: dict[str, Any]) -> None:
    typer.echo(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _report(obj: dict[str, Any], as_json: bool) -> None:
    if as_json:
        _emit(obj)
    else:
        typer.echo(f"Error: {obj['message']}", err=True)
        if obj.get("hint"):
            typer.echo(obj["hint"], err=True)


app = typer.Typer(
    cls=_CleanErrors,
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode=None,
    help="FreeAll: claim, check in and track the world's high-value official free offers.",
)
catalog_app = typer.Typer(help="Catalog maintenance (validate, README table, link-check).")
secret_app = typer.Typer(help="Local credential store (OS keyring). Secrets never leave this machine.")
settings_app = typer.Typer(help="Apply settings exported from the report.")
onboard_app = typer.Typer(
    help="Sign-up queue: pending -> signed_up | failed (reason) | needs_human (steps) | skipped.",
    no_args_is_help=True,
)
app.add_typer(onboard_app, name="onboard")
app.add_typer(catalog_app, name="catalog")
app.add_typer(secret_app, name="secret")
app.add_typer(settings_app, name="settings")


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
    agent: str | None = typer.Option(None, "--agent", help="Your agent: " + " | ".join(doctor.AGENTS)),
    browser: str | None = typer.Option(
        None, "--browser", help="playwright (FreeAll's local browser) | agent (your agent's own browser)"
    ),
    yes: bool = typer.Option(False, "--yes", "-y", help="Non-interactive: use flags/defaults, ask nothing."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Set up: agent + browser, emails, region, timezone, which requirements you accept."""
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
                    {"key": "timezone", "question": "Which timezone? (IANA name, e.g. Asia/Shanghai)"},
                    {
                        "key": "agent",
                        "question": "Which agent runs FreeAll, and does it use its own browser or FreeAll's Playwright?",
                        "choices": list(doctor.AGENTS),
                        "browser_choices": list(doctor.BROWSERS),
                    },
                    {
                        "key": "accept",
                        "question": "Which can you provide? email, github, google, phone, card, id, desktop-app, application",
                        "default": "email,github,google",
                    },
                ],
                "then": "freeall init --yes --email X --region XX --timezone Area/City --accept email,github,google "
                "--agent claude-code --browser agent",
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
    if agent:
        if agent not in doctor.AGENTS:
            raise typer.BadParameter(f"--agent must be one of {', '.join(doctor.AGENTS)}")
        cfg.setdefault("agent", {})["name"] = agent
    if browser:
        if browser not in doctor.BROWSERS:
            raise typer.BadParameter(f"--browser must be one of {', '.join(doctor.BROWSERS)}")
        cfg.setdefault("agent", {})["browser"] = browser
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
    explicit = set(_csv(enable)) if enable not in (None, "checkins", "all") else set()
    for cid in chosen:
        ch = cfg.setdefault("channels", {}).get(cid)
        if ch is not None and ch.get("enabled") is False and cid not in explicit:
            continue  # re-running init never turns back on a channel you switched off
        cfgmod.channel(cfg, cid)["enabled"] = True
    p = cfgmod.save(cfg)
    by_cat = {c: [o.id for o in elig if o.category == c] for c in cat.CATEGORIES}
    _out(
        {
            "status": "ok",
            "config": str(p),
            "eligible": by_cat,
            "enabled": sorted(chosen),
            "agent": cfg.get("agent"),
            "next": ["freeall onboard next --json", "freeall schedule --propose --json"],
        },
        as_json,
        f"Saved {p}\nEligible: {len(elig)} of {len(offers)} offers "
        + " · ".join(f"{cat.CATEGORY_LABEL[c][0]} {len(v)}" for c, v in by_cat.items())
        + f"\nCheck-in channels (start once you've signed up): {', '.join(sorted(chosen)) or '-'}"
        + "\nNext: freeall onboard next   (sign up, one offer at a time), then freeall schedule --propose",
    )


# ---------------------------------------------------------------- doctor
@app.command("doctor")
def doctor_cmd(
    agent: str | None = typer.Option(None, "--agent", help="Your agent: " + " | ".join(doctor.AGENTS)),
    browser: str | None = typer.Option(None, "--browser", help="playwright | agent"),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Check the environment and print the exact next steps (start here)."""
    if agent and agent not in doctor.AGENTS:
        raise typer.BadParameter(f"--agent must be one of {', '.join(doctor.AGENTS)}")
    if browser and browser not in doctor.BROWSERS:
        raise typer.BadParameter(f"--browser must be one of {', '.join(doctor.BROWSERS)}")
    rep = doctor.run(agent, browser)
    _out(rep, as_json, doctor.format_text(rep))


# ---------------------------------------------------------------- list / show
@app.command("list")
def list_cmd(
    category: str | None = typer.Option(None, help="one-time | daily-checkin | evergreen"),
    group: str | None = typer.Option(None, help="Product group: " + " | ".join(cat.GROUPS)),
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
    if group:
        offers = [o for o in offers if o.group == group]
    rows = [o.summary() for o in offers]
    text = "\n".join(
        f"{r['tier']}  {r['id']:<26} {r['value']:<10} {r['cadence']:<10} {','.join(r['requirements']):<22} {r['what']}"
        for r in rows
    )
    _out(rows, as_json, text or "(no offers)")


@app.command()
def show(offer_id: str, as_json: bool = typer.Option(False, "--json")) -> None:
    """Show one offer and its SOP."""
    o = _offer_or_exit(offer_id, as_json)
    sop = paths.sop_dir() / f"{o.id}.md"
    sop_text = sop.read_text(encoding="utf-8") if sop.exists() else ""
    _out(
        {**o.data, **o.summary(), "sop": sop_text},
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
        targets = [
            o
            for o in cat.eligible(cat.load(), prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))
            if onboarding.status_of(state, o.id) == "pending"
            or (
                onboarding.status_of(state, o.id) == "failed"
                and onboarding.retry_due(onboarding.record_of(state, o.id))
                and not onboarding.blocked(state, o.id)
            )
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
        if not dry_run:
            res["signup"] = _claim_to_signup(state, o, res)
        results.append(res)
        if res["status"] in {"ok", "already", "reminder"} and o.category == "daily-checkin":
            cfgmod.channel(cfg, o.id)["enabled"] = True
    if not dry_run:
        st.save(state)
        cfgmod.save(cfg)
    raise typer.Exit(_print_results(results, as_json))


def _claim_to_signup(state: dict, o: cat.Offer, res: dict) -> str:
    """Map an adapter claim result onto the sign-up queue."""
    s = res.get("status")
    if s in {"ok", "already"}:
        onboarding.mark(state, o, "signed_up")
    elif s == "needs_human":
        onboarding.mark(state, o, "needs_human", reason=res.get("message") or None, steps=res.get("human_steps"))
    elif s in {"failed", "login_expired"}:
        onboarding.mark(state, o, "failed", reason=res.get("message") or s)
    return onboarding.status_of(state, o.id)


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
        msg = str(e) if isinstance(e, FreeAllError) else str(e.args[0])
        _report(
            {"status": "error", "error": "unknown_offer", "message": msg, "hint": "See `freeall list` for the ids."},
            as_json,
        )
        raise typer.Exit(1) from e


def _fail(msg: str, as_json: bool, error: str = "invalid") -> None:
    _report({"status": "error", "error": error, "message": msg, "hint": None}, as_json)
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


# ---------------------------------------------------------------- onboarding
def _onboard_queue(cfg: dict, state: dict) -> dict:
    prof = cfg["profile"]
    offers = cat.load()
    elig = {o.id for o in cat.eligible(offers, prof.get("region"), prof.get("accept", []), prof.get("min_tier", "B"))}
    return onboarding.queue(state, offers, elig)


@onboard_app.command("list")
def onboard_list(
    status: str | None = typer.Option(None, "--status", help="Only one state: " + " | ".join(onboarding.STATES)),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """The sign-up queue with every offer's state."""
    q = _onboard_queue(cfgmod.load(), st.load())
    if status:
        q["items"] = [i for i in q["items"] if i["status"] == status]
    head = " · ".join(f"{k} {v}" for k, v in q["counts"].items())
    rows = "\n".join(
        f"{i['status']:<12} {i['id']:<26} {i['value']:<10} {','.join(i['requirements']):<20} "
        + (i["reason"] or (", ".join(i["steps"]) if i["steps"] else ""))
        for i in q["items"]
    )
    _out(q, as_json, f"{head}\nnext: {q['next'] or '-'}\n{rows}")


@onboard_app.command("next")
def onboard_next(as_json: bool = typer.Option(False, "--json")) -> None:
    """The next offer to sign up for: what you get, what it needs, the SOP, and how to report the outcome."""
    cfg, state = cfgmod.load(), st.load()
    q = _onboard_queue(cfg, state)
    if not q["next"]:
        _out(
            {"status": "done", "counts": q["counts"], "waiting_on_you": q["waiting_on_you"]},
            as_json,
            "Nothing left to sign up for right now."
            + (f" Waiting on you: {', '.join(q['waiting_on_you'])}" if q["waiting_on_you"] else ""),
        )
        return
    item = next(i for i in q["items"] if i["id"] == q["next"])
    sop = paths.sop_dir() / f"{item['id']}.md"
    out = {
        "status": "next",
        "offer": item,
        "sop": sop.read_text(encoding="utf-8") if sop.exists() else None,
        "human_steps": item["human_steps"],
        "ask_user": (
            f"{item['name']} needs your {', '.join(item['human_steps'])}. Do it yourself when the page asks; I'll wait."
            if item["human_steps"]
            else None
        ),
        "then": [
            f"freeall onboard mark {item['id']} --status signed_up --account <your email>",
            f'freeall onboard mark {item["id"]} --status failed --reason "what went wrong"',
            f"freeall onboard mark {item['id']} --status needs_human --steps phone,card",
            f"freeall onboard mark {item['id']} --status skipped",
        ],
        "counts": q["counts"],
    }
    text = (
        f"Next: {item['name']} ({item['tier']}, {item['value']}) — {item['offer']}\n"
        f"Needs: {', '.join(item['requirements'])} · {item['region']} · {item['cadence']}\n"
        f"Go to: {item['url']}\n"
        + (f"You do: {', '.join(item['human_steps'])}\n" if item["human_steps"] else "")
        + ("(retry after a failed attempt: " + str(item["reason"]) + ")\n" if item["status"] == "failed" else "")
        + "Then: freeall onboard mark "
        + item["id"]
        + " --status signed_up|failed|needs_human|skipped"
    )
    _out(out, as_json, text)


@onboard_app.command("mark")
def onboard_mark(
    offer_id: str = typer.Argument(..., help="Offer id."),
    status: str = typer.Option(..., "--status", help=" | ".join(onboarding.STATES)),
    reason: str | None = typer.Option(None, "--reason", help="Why it failed / what is needed. Never a secret."),
    steps: str | None = typer.Option(None, "--steps", help="needs_human: comma list, e.g. phone,card,captcha"),
    account: str | None = typer.Option(None, "--account", help="signed_up: which of YOUR accounts (email/handle)."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Record how a sign-up went. A failed sign-up is retried later; check-ins wait until it's signed_up."""
    o = _offer_or_exit(offer_id, as_json)
    cfg, state = cfgmod.load(), st.load()
    try:
        rec = onboarding.mark(state, o, status, reason=reason, steps=_csv(steps) or None, account=account)
    except ValueError as e:
        _fail(str(e), as_json)
    if rec["status"] == "signed_up" and o.category == "daily-checkin":
        cfgmod.channel(cfg, o.id)["enabled"] = True
    st.save(state)
    cfgmod.save(cfg)
    q = _onboard_queue(cfg, state)
    rec["queue"] = {"counts": q["counts"], "next": q["next"]}
    extra = ""
    if rec["status"] == "failed":
        extra = (
            " (gave up after 3 tries; reset with --status pending)"
            if rec.get("gave_up")
            else (
                f" (still in back-off: same attempt, retry after {rec.get('next_retry')})"
                if rec.get("early")
                else f" (retry after {rec.get('next_retry')})"
            )
        )
    _out(rec, as_json, f"{o.id}: {rec['status']}{extra} · next: {q['next'] or '-'}")


# ---------------------------------------------------------------- schedule
@app.command()
def schedule(
    time: str | None = typer.Option(None, "--time", help="Daily check-in time HH:MM (local). Default 09:10."),
    channel: list[str] = typer.Option(None, "--channel", help="Per-channel time, e.g. dreamina=14:10 (repeatable)."),
    catch_up: bool = typer.Option(True, "--catch-up/--no-catch-up", help="Hourly catch-up for cooldowns and retries."),
    max_attempts: int | None = typer.Option(None, "--max-attempts", help="Retries per channel per day (default 3)."),
    kind: str | None = typer.Option(None, help="cron | launchd | schtasks (auto-detected)."),
    propose: bool = typer.Option(False, "--propose", help="Show the recommended schedule and the question to ask."),
    agent_managed: bool = typer.Option(
        False, "--agent-managed", help="Your agent runs its own scheduler: save the time, install nothing."
    ),
    print_only: bool = typer.Option(False, "--print", help="Show the entry without installing it."),
    uninstall: bool = typer.Option(False, "--uninstall"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Accept the default time without asking."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Propose, then install the daily check-in (cron / launchd / Task Scheduler, or your agent's scheduler)."""
    cfg = cfgmod.load()
    if propose:
        prop = scheduler.propose(cfg, st.load())
        lines = [f"{r['time']}  {r['what']}: {r['command']}" for r in prop["runs"]]
        if prop["catch_up"]:
            lines.append("hourly  catch-up: missed runs, cooldown channels, retries")
        lines.append(f"retries: at most {prop['max_attempts']} per channel per day")
        _out({"status": "needs_input", **prop}, as_json, "\n".join(lines) + "\n" + prop["question"])
        raise typer.Exit(EXIT_NEEDS_INPUT)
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
    try:
        cfg["schedule"]["time"] = cfgmod.validate_time(time)
        for spec in channel or []:
            cid, _, hhmm = spec.partition("=")
            cfgmod.channel(cfg, cid.strip())["time"] = cfgmod.validate_time(hhmm)
    except ValueError as e:
        raise typer.BadParameter(str(e)) from e
    cfg["schedule"]["catch_up"] = catch_up
    if max_attempts is not None:
        cfg["schedule"]["max_attempts"] = max(1, max_attempts)
    per = {c: v["time"] for c, v in cfg.get("channels", {}).items() if v.get("time")}
    if agent_managed:
        cfg["schedule"]["installed"] = "agent"
        cfgmod.save(cfg)
        prop = scheduler.propose(cfg, st.load())
        return _out(
            {"status": "ok", "kind": "agent", "time": cfg["schedule"]["time"], "runs": prop["runs"]},
            as_json,
            "Saved. Create these runs in your agent's scheduler:\n"
            + "\n".join(f"  {r['time']}  {r['what']}" for r in prop["runs"]),
        )
    mode = (cfg.get("agent") or {}).get("browser")
    if mode == "agent" and kind is None:
        # FreeAll's own `checkin --due` drives Playwright; with browser: agent the agent does the check-ins,
        # so an OS entry would run the wrong thing. Point to the agent-managed path instead.
        cfgmod.save(cfg)
        prop = scheduler.propose(cfg, st.load())
        _out(
            {
                "status": "needs_input",
                "mode": "agent",
                "entry": None,
                "runs": prop["runs"],
                "question": "Your agent does the check-ins in its own browser, so FreeAll installs no OS entry. "
                "Create these runs in your agent's scheduler, then confirm with --agent-managed. "
                "(To run FreeAll's own Playwright check-ins instead, pass --kind cron|launchd|schtasks.)",
                "then": f"freeall schedule --time {cfg['schedule']['time']} --agent-managed --json",
            },
            as_json,
            "browser: agent — your agent runs the check-ins, so no cron/launchd entry is installed.\n"
            + "\n".join(f"  {r['time']}  {r['what']}" for r in prop["runs"])
            + f"\nCreate these in your agent's scheduler, then: freeall schedule --time {cfg['schedule']['time']} --agent-managed",
        )
        raise typer.Exit(EXIT_NEEDS_INPUT)
    k = kind or scheduler.detect()
    if print_only:
        cfgmod.save(cfg)
        entry = scheduler.install(cfg, k, dry_run=True)
        return _out({"status": "ok", "kind": k, "entry": entry}, as_json, entry)
    msg = scheduler.install(cfg, k)
    cfg["schedule"]["installed"] = k
    cfgmod.save(cfg)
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
    png_width: int = typer.Option(1440, "--png-width", help="PNG viewport width in CSS px (390 = iPhone)."),
    lang: str | None = typer.Option(None, "--lang", help="Default language of the page: en | zh (viewer can switch)."),
    date: str | None = typer.Option(None, "--date", help="Render a past day (YYYY-MM-DD) instead of today."),
    demo: bool = typer.Option(False, "--demo", help="Render with fake demo data."),
    open_: bool = typer.Option(False, "--open", help="Open in the browser."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Generate today's HTML report (single self-contained file)."""
    if demo:
        cfg, state = report.demo()
        ctx = report.build_context(cfg, state, now=report.DEMO_NOW, generated=report.DEMO_NOW)
    else:
        cfg, state = cfgmod.load(), st.load()
        try:
            when = report.end_of_day(date) if date else None
        except ValueError as e:
            raise typer.BadParameter(str(e)) from e
        ctx = report.build_context(cfg, state, now=when)
    if lang:
        if lang not in {"en", "zh"}:
            raise typer.BadParameter("--lang must be en or zh")
        ctx["lang"] = lang
    p = report.write(ctx, out)
    shot: str | None = None
    shot_error: str | None = None
    if png is not None:
        try:
            shot = str(report.screenshot(p, png, width=png_width))
        except Exception as e:  # noqa: BLE001 - the HTML is still the deliverable
            shot_error = (str(e).strip().splitlines() or ["unknown"])[0]
    if open_:
        webbrowser.open(p.resolve().as_uri())
    _out(
        {
            "status": "ok",
            "path": str(p),
            "png": shot,
            "png_error": shot_error,
            "date": ctx["today"],
            "summary": ctx["summary"],
            "needs_you": ctx["needs"],
            "onboarding": ctx["onboard"]["counts"],
            "todo": {
                "needs_human": ctx["human"],
                "use_soon": [{"id": u["id"], "days": u["days"], "expires": u["expires"]} for u in ctx["use_soon"]],
                "expiring": ctx["expiring"],
                "new": [n["id"] for n in ctx["new"]],
            },
        },
        as_json,
        str(p) + (f"\nPNG failed: {shot_error}" if shot_error else (f"\n{shot}" if shot else "")),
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


def main() -> None:
    """Console entry point (`freeall`)."""
    app()


if __name__ == "__main__":
    main()
