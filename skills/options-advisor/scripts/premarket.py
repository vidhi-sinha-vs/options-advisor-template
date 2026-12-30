"""Pre-market job: run the scan, render the readout, flag what is new.

Why this exists (audit 2026-11-24, F-C10): the system had no clock. A written
level or a loss line could fire and sit unseen until she opened a session —
one trigger went 13 sessions — and her first question of the day waited 17 to
19 minutes while the scan ran in front of her. This job does that work before
she sits down.

What it is, and is not:
  - Deterministic code. No model is called. It advises nobody and decides
    nothing; it runs the same `screener.run_scan` and `readout.render_scan`
    the advisor would.
  - It writes `store/dashboard/morning.md` (the default readout) and
    `morning-full.md` (everything), and the scan writes its own stamp, so the
    day's first question does not re-run it. Nothing leaves `store/`, with
    the one exception named below (a usage line).
  - It raises ONE desktop notification, and only for items that are new since
    its last run: a loss line fired, a written level that first fired within
    two sessions, a plan due today, or a scan that failed or was incomplete.
  - A failed scan REPLACES the morning file with the failure. Yesterday's
    readout must never be left looking current.
  - It scores the forecast ledger (`scorer.score`): every frozen proposal row
    whose expiry or review date has come due gets its outcome appended to
    `store/ledger/outcomes.jsonl`, from COMPLETED daily closes only — never
    today's forming bar. Nothing else calls the scorer, so this is what fills
    the scoreboard. A scoring failure is one line in the result and never
    fails the job; that file is the only thing written outside the dashboard
    folder and the scan's own stamp.
  - It writes nothing outside `store/`. The usage log gets no line from this
    job, and the scan it runs is silenced as well (`usagelog.engine_entry`
    with an outcome of None), so a tracked file is never left changed by a
    run that happens outside a session.

Scheduling is hers to switch on (reference/CLAUDE-CODE-SETUP.md, "Pre-market
job"); nothing in the repo installs it.

    .venv/bin/python skills/options-advisor/scripts/premarket.py
"""
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import usagelog  # noqa: E402 — needs the path line above when run as a script

_NEW_LEVEL_SESSIONS = 2     # a level counts as new for the scan day and the session before


def _day(d):
    if isinstance(d, date):
        return d
    return datetime.strptime(str(d)[:10], "%Y-%m-%d").date()


def _sessions_back(day, n):
    """The weekday `n` sessions before `day` (no holiday calendar)."""
    d = day
    while n > 0:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def find_alerts(result, today):
    """Items worth a notification, each with a stable key for de-duplication."""
    today = _day(today)
    alerts = []
    lt = result.get("loss_triggers") or {}
    for kind, items in (("loss_line", lt.get("fired") or []), ("loss_line", lt.get("quote_fired") or [])):
        for x in items:
            if not isinstance(x, dict):
                continue
            key = "loss:{}:{}:{}:{}".format(x.get("symbol"), x.get("type"), x.get("strike"), x.get("expiration"))
            if key not in {a["key"] for a in alerts}:
                alerts.append({"kind": kind, "key": key, "symbol": x.get("symbol")})
    floor = _sessions_back(today, _NEW_LEVEL_SESSIONS - 1)
    for x in (result.get("price_levels") or {}).get("fired") or []:
        if not isinstance(x, dict) or not x.get("first_fired"):
            continue
        try:
            first = _day(x["first_fired"])
        except ValueError:
            continue
        if first >= floor:
            alerts.append({"kind": "level", "symbol": x.get("symbol"),
                           "key": "level:{}:{}:{}:{}".format(x.get("symbol"), x.get("dir"), x.get("level"), x.get("set"))})
    for x in (result.get("dated_plans") or {}).get("due_today") or []:
        if isinstance(x, dict):
            alerts.append({"kind": "plan_due", "symbol": None,
                           "key": "plan:{}:{}".format(x.get("slug"), x.get("due"))})
    return alerts


def _message(new):
    def count(kind):
        return sum(1 for a in new if a["kind"] == kind)
    bits = []
    for kind, one, many in (("loss_line", "loss line", "loss lines"),
                            ("level", "written level", "written levels"),
                            ("plan_due", "plan due", "plans due")):
        n = count(kind)
        if n:
            bits.append("{} {}".format(n, one if n == 1 else many))
    names = sorted({a["symbol"] for a in new if a.get("symbol")})
    tail = " ({})".format(", ".join(names[:6])) if names else ""
    return "New this morning: " + ", ".join(bits) + tail + " — open the morning readout."


def _default_scan(store_dir, memory_dir):
    import marketdata
    import screener
    import usermemory
    fact = usermemory.get_fact(memory_dir, "watch-universe")
    if fact is None:
        raise RuntimeError("memory fact 'watch-universe' not found")
    symbols = screener.parse_universe(fact["body"])
    kw = {}
    try:
        kw["leap_r"] = marketdata.risk_free_rate()["rate"]
    except Exception:  # noqa: BLE001 — the scan runs without a rate, as the skill prescribes
        pass
    return screener.run_scan(symbols, store_dir=store_dir, memory_dir=memory_dir, **kw)


def desktop_notify(message):
    """macOS notification. Raises on failure; `run` reports it and carries on."""
    script = 'display notification {} with title "Options advisor"'.format(json.dumps(message))
    subprocess.run(["osascript", "-e", script], check=True, capture_output=True, timeout=15)


def _write(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def _bar_day(bar):
    """Session date (YYYY-MM-DD) of a daily bar — the feed stamps it at the session's start."""
    import marketdata
    return marketdata._bar_date(bar).isoformat()


def default_close_on(today=None, now=None, client=None):
    """The scorer's `close_on(symbol, date_iso)` over marketdata's daily bars.

    COMPLETED closes only. A date after `today`, or a session that has not
    closed as of `now` (16:00 New York — today's bar on a pre-market run is
    still forming), returns None without a request. A day with no bar (a
    holiday) returns None: nothing is borrowed from a neighbouring day. A
    failed fetch also returns None — the row stays pending and is retried on
    the next run — and is noted on `close_on.errors`.
    """
    import marketdata
    today = _day(today or date.today())
    now = now or datetime.now(timezone.utc)
    box = {"client": client}

    def close_on(symbol, date_iso):
        day = _day(date_iso)
        if day > today or not marketdata._session_closed(day, now):
            return None
        try:
            if box["client"] is None:
                box["client"] = marketdata.PolygonClient()
            bars = box["client"].daily_bars(str(symbol).upper(), day.isoformat(), day.isoformat())
        except Exception as e:  # noqa: BLE001 — one dead fetch never stops the scoring pass
            close_on.errors.append("{} {}: {}: {}".format(
                symbol, date_iso, type(e).__name__, " ".join(str(e).split())[:120]))
            return None
        for b in bars or []:
            if (isinstance(b, dict) and b.get("t") is not None and b.get("c") is not None
                    and _bar_day(b) == day.isoformat()):
                return b["c"]
        return None

    close_on.errors = []
    return close_on


def _score(out, store_dir, close_on, today):
    """Score every frozen forecast that has come due (`scorer.score`).

    Nothing else calls the scorer, so without this the scoreboard never fills.
    A failure here is ONE line in the result and never fails the job; a close
    that could not be fetched leaves its row pending for the next run.
    """
    before = None
    try:
        import ledger
        import scorer
        before = len(ledger.read_outcomes(str(store_dir)))
        fn = close_on or default_close_on(today=today)
        scorer.score(str(store_dir), fn, today.isoformat())
        errors = list(getattr(fn, "errors", None) or [])
        if errors:
            out["score_error"] = "{} close{} could not be fetched (still pending): {}".format(
                len(errors), "" if len(errors) == 1 else "s", errors[0])
    except Exception as e:  # noqa: BLE001 — scoring must never fail the morning job
        out["score_error"] = "scoring did not finish — {}: {}".format(
            type(e).__name__, " ".join(str(e).split())[:200])
    try:
        import ledger
        if before is not None:
            out["scored"] = len(ledger.read_outcomes(str(store_dir))) - before
    except Exception:  # noqa: BLE001
        pass


# The job keeps its promise that nothing leaves `store/`: it writes no usage line.
# It is still an engine entry point so that the scan it runs is silent too —
# only the outermost entry point writes, and this one's outcome is always None.
@usagelog.engine_entry("discover", "premarket", outcome=lambda out: None, user="scheduled-task")
def run(store_dir, memory_dir, today=None, scan_fn=None, notify=None, close_on=None, quiet=False):
    """One pre-market pass. Returns {code, alerts, new_alerts, notified, scored, ...}.

    `scan_fn`, `notify` and `close_on` are injected for tests; the defaults
    are the real scan, a macOS notification and `default_close_on` (completed
    daily closes from marketdata). Never raises: a failure is written into the
    morning file and returned as code 1. `scored` counts the outcomes the
    scorer appended this run; `score_error` is None or one line.

    `quiet=True` is the trial run (`--no-notify`): everything is written and
    scored as usual, but nothing is shown, so nothing is marked as shown — the
    next real run still raises the notification.
    """
    today = _day(today or date.today())
    out = {"code": 0, "alerts": [], "new_alerts": [], "notified": False, "skipped": None,
           "scored": 0, "score_error": None}
    if today.weekday() >= 5:
        out["skipped"] = "weekend"
        return out
    notify = notify or desktop_notify
    dash = Path(store_dir) / "dashboard"
    dash.mkdir(parents=True, exist_ok=True)
    header = "<!-- pre-market readout written {} for {} -->\n".format(
        datetime.now().strftime("%Y-%m-%d %H:%M"), today.isoformat())

    def send(message):
        if quiet:
            return
        try:
            notify(message)
            out["notified"] = True
        except Exception:  # noqa: BLE001 — a missing notification centre must not fail the job
            out["notified"] = False

    try:
        result = scan_fn() if scan_fn else _default_scan(store_dir, memory_dir)
        import readout
        brief = readout.render_scan(result, memory_dir=memory_dir, store_dir=store_dir, today=today)
        full = readout.render_scan(result, memory_dir=memory_dir, store_dir=store_dir, today=today, detail=True)
    except Exception as e:  # noqa: BLE001
        _write(dash / "morning.md", header + "\n> **The pre-market scan did not run** ({}: {}). "
               "There is no readout for {} yet — run the scan in a session.\n".format(
                   type(e).__name__, str(e)[:200], today.isoformat()))
        out.update(code=1, error="{}: {}".format(type(e).__name__, e))
        send("The pre-market scan did not run — open a session to run it.")
        _score(out, store_dir, close_on, today)     # outcomes do not depend on the scan
        return out

    _score(out, store_dir, close_on, today)
    degraded = bool(result.get("degraded"))
    if degraded:
        brief = ("> **This scan is incomplete** ({}). Treat nothing below as today's full picture.\n\n"
                 .format(result.get("degraded_reason") or "too few names fetched")) + brief
    _write(dash / "morning.md", header + brief)
    _write(dash / "morning-full.md", header + full)

    alerts = find_alerts(result, today)
    seen_path = dash / ".alerts-seen.json"
    try:
        seen = set(json.loads(seen_path.read_text()))
    except (OSError, ValueError):
        seen = set()
    new = [a for a in alerts if a["key"] not in seen]
    out.update(alerts=alerts, new_alerts=new)
    if degraded:
        out["code"] = 1
        send("The pre-market scan is incomplete — the morning readout says why.")
    elif new:
        send(_message(new))
    # remember only what is still live, so a level that fires again later is news again
    if not quiet:
        _write(seen_path, json.dumps(sorted({a["key"] for a in alerts})))
    return out


def main(argv=None):
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[3])
    os.chdir(root)
    quiet = "--no-notify" in (argv or sys.argv[1:])
    out = run("store", "memory", quiet=quiet)
    if out.get("skipped"):
        print("premarket: skipped ({})".format(out["skipped"]))
    else:
        print("premarket: {} item(s), {} new, notified={}, {} outcome(s) scored{}{}".format(
            len(out["alerts"]), len(out["new_alerts"]), out["notified"], out["scored"],
            " — scoring: " + out["score_error"] if out.get("score_error") else "",
            " — FAILED: " + out["error"] if out.get("error") else ""))
    return out["code"]


if __name__ == "__main__":
    sys.exit(main())
