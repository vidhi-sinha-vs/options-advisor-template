"""Usage telemetry — how the advisor is actually used, for improving it.

Append-only, pattern-level event log in a single <usage_dir>/events.jsonl (one
JSON object per line). Identity lives in the `user` *field*, never the filename —
a personal plugin sees the same human under several session identities
(git user.name, an email slug, a "cowork" fallback), and putting any of those in
the path fragments the log into parallel files. One file makes that impossible;
per-user views come from filtering the `user` field. The goal is to learn *what
people ask for and where the system falls short* — NOT to record anyone's private
financial numbers.

PRIVACY (enforced by convention, see reference/USAGE-TRACKING.md):
  - Log patterns: which workflow, intent category, tickers, scripts hit,
    outcome, and friction (what was missing / hard / errored).
  - NEVER log raw position sizes, dollar amounts, account values, or screenshots.
    Those live in the gitignored store/ and never belong here.

WHO WRITES (audit 2026-11-24): the model used to append an event at the end of
almost every interaction — 84% of turns, in front of the answer. Which workflow
ran is a fact the engine already has, so the engine's entry points write that
line themselves (`engine_entry` / `engine_event`, marked `source="code"`), and
the model's remaining job is a `friction` event when something failed.
`summarize` counts an INTERACTION once whichever of the two wrote about it.

Mirrors the project's other deterministic, unit-tested scripts.
"""
import functools
import inspect
import json
import os
import re
import subprocess
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path

import privacy

# "discover" added 2026-07-29 (audit F-A17): W6 had no bucket, so any attempt to
# log the daily screener coerced silently to "other" and 0 of 338 events
# identified a scan — whether the daily scan ever fired was unmeasurable.
WORKFLOWS = ("ingest", "advise", "learn", "discover", "other")

# How many recent tagged advise events the windowed north star reads. The
# lifetime average hid a 0.40 regime behind a 0.761 headline (audit F-A7).
RECENT_WINDOW = 10
# Recent-vs-baseline gap that counts as a regression worth surfacing.
REGRESSION_DELTA = 0.15
# The regression baseline: the tagged events immediately BEFORE the recent
# window, capped at this many. Not lifetime — a lifetime baseline contains the
# regime it judges and self-extinguishes as the regime persists (audit
# 2026-08-07, F-B9: flag read True 7/29 and False 8/07 while the regime
# worsened). Cold-start default (P24), not tuned.
BASELINE_WINDOW = 40
# How cleanly the deterministic path served the ask (reference/METRICS.md):
# "full" = gated path end-to-end; "partial" = path ran but needed a manual
# supplement; "manual" = no path existed, reasoned by hand. Empty = untagged
# (legacy events predate the field).
HANDLED = ("full", "partial", "manual")
LOG_FILE = "events.jsonl"

# An event the engine wrote carries source="code". A line with no `source` was
# written by the model — every line before 2026-11-24 — so nothing is migrated.
CODE = "code"
# The one path override for engine events: a usage folder, or "off". evalrun
# sets it to each eval workspace's own folder; nothing else needs to.
USAGE_DIR_ENV = "OPTIONS_ADVISOR_USAGE_DIR"
# evals/fixtures/build_fixture.py leaves this at the root of an eval workspace.
EVAL_MARKER = ".eval-fixture.json"
# Two events of one user belong to one interaction when they are at most this
# far apart (and their checkpoint stamps, where both have one, agree). Measured
# on the local transcripts 2026-11-24, counts only: of 372 gaps between engine
# calls inside one turn, 95% were under 14.2 minutes, and 365 of 368 usage-log
# calls came within 10 minutes of the turn's last engine call. Not a strategy
# number; re-measure it if the shape of a turn changes.
INTERACTION_GAP_MIN = 15
# A code-only interaction is filed under the workflow nearest the ask: a scan
# that ran ahead of an advise call belongs to the advise interaction.
_WORKFLOW_RANK = ("advise", "ingest", "learn", "discover", "other")
# Fixed vocabulary for engine events — a slug, never a sentence. An exception
# message or a rendered line cannot match, so no figure from her book can ride
# in on an event that no person reviewed.
_SLUG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
_SLUG_MAX = 40
_MODULE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,39}")
_TICKER = re.compile(r"[A-Z]{1,6}(?:[.-][A-Z]{1,2})?")
_MAX_SYMBOLS = 12

# This is a single-owner personal plugin. The owner shows up under several raw
# session identities (git user.name typed two ways, an email-derived slug, a
# "cowork" fallback when identity is unset). Folding the known aliases to one
# canonical slug keeps `summarize()`'s by-user view unified. This is a *display*
# nicety on a field — it can never fragment storage (that's the single-file
# guarantee), so a missing alias just shows an extra bucket, nothing worse.
CANONICAL_USER = "owner"
_OWNER_ALIASES = {"owner", "cowork", "owner.name-example.com"}


def _now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe(user):
    """Normalize an identity to a stable, canonical slug for the `user` field.

    Lower-cases (so "Owner" and "owner" don't split) and folds the owner's known
    session aliases to one slug, so `summarize()`'s by-user counts stay unified.
    """
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", (user or "unknown").strip().lower()).strip("-")
    slug = slug or "unknown"
    return CANONICAL_USER if slug in _OWNER_ALIASES else slug


def _path(usage_dir):
    return Path(usage_dir) / LOG_FILE


def log_event(usage_dir, user, workflow, intent, *, symbols=None,
              scripts_used=None, outcome="", friction="", notes="",
              handled="", ts=None, turn=None):
    """Append one usage event. Returns the stored record.

    workflow: one of WORKFLOWS. intent: short category (e.g. "covered-call",
    "roll", "assignment", "ingest-screenshot"). friction: the most useful
    field — what the user wanted that the system couldn't do cleanly.
    handled: one of HANDLED — how cleanly the deterministic path served the
    ask; feeds the clean-decision rate (reference/METRICS.md).
    turn: leave it alone — the checkpoint stamp (`_turn_stamp`) is read from
    the repo; tests pass one to place an event in an interaction.
    """
    # events.jsonl is TRACKED and pushed; USAGE-TRACKING.md:28-29 forbids
    # financials here absolutely. Gate before writing (audit F-A1).
    for _field, _val in (("outcome", outcome), ("friction", friction),
                         ("notes", notes), ("intent", intent)):
        privacy.assert_clean(_val, _field, f"{workflow}/{intent}")
    if workflow not in WORKFLOWS:
        workflow = "other"
    # `handled` used to be an optional kwarg that silently coerced any invalid
    # value to "" — which is the whole explanation for 81 untagged events, each a
    # call that violated a documented MUST and returned success (audit F-A7).
    # Advise events feed the north star, so there it is required and loud.
    if handled and handled not in HANDLED:
        raise ValueError(
            f"handled={handled!r} is not one of {HANDLED}. It feeds the "
            "clean-decision rate (reference/METRICS.md), so a wrong value is "
            "worse than a missing one."
        )
    if workflow == "advise" and not handled:
        raise ValueError(
            "handled is required on an advise event — it is the north star's only "
            f"input. Pass one of {HANDLED}: 'full' if the deterministic path served "
            "the ask end-to-end, 'partial' if it ran but needed a manual "
            "supplement, 'manual' if no path existed and you reasoned by hand."
        )
    record = {
        "ts": ts or _now_iso(),
        "user": _safe(user),
        "workflow": workflow,
        "intent": intent,
        "symbols": [s.upper() for s in (symbols or [])],
        "scripts_used": list(scripts_used or []),
        "outcome": outcome,
        "friction": friction,
        "notes": notes,
        "handled": handled,
    }
    return _append(usage_dir, record, turn)


def _append(usage_dir, record, turn=None):
    """Stamp the checkpoint the event follows, then append the line."""
    p = _path(usage_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    stamp = _turn_stamp(p.parent) if turn is None else turn
    if stamp:
        record["turn"] = stamp
    with p.open("a") as f:
        f.write(json.dumps(record) + "\n")
    return record


def _git(cwd, *args):
    """One line of git output, or "" — never raises (no git, no repo, a hang)."""
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                           text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:  # noqa: BLE001 — a missing git must not cost an event
        return ""


def _turn_stamp(usage_dir):
    """The commit this event is being written on top of, or "".

    The Stop hook commits the usage log after every interaction
    (scripts/checkpoint.sh), so the events of one interaction are all written on
    the same commit and the next interaction's on a later one. That makes HEAD
    the only interaction boundary a subprocess can see, and `summarize` uses it
    to keep two interactions a few minutes apart from merging. It is evidence,
    not a guarantee: where the hook does not commit (off `main`, sync switched
    off, a blocked checkpoint) the stamp stands still and the clock decides.
    """
    d = Path(usage_dir).resolve()
    if not any((a / ".git").exists() for a in (d, *d.parents)):
        return ""                       # not a repo: skip the subprocess
    return _git(d, "rev-parse", "HEAD")[:10]


def read_events(usage_dir, user=None, source=None):
    """All events (optionally filtered to one user), oldest first.

    `user` filters on the record's `user` field (slugged the same way it was
    stored), so it works regardless of which raw identity wrote the event.
    `source` keeps one writer's events: "code" (the engine) or "model".
    """
    fp = _path(usage_dir)
    if not fp.exists():
        return []
    want = _safe(user) if user else None
    events = []
    for line in fp.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        e = json.loads(line)
        if want is not None and e.get("user") != want:
            continue
        if source is not None and (e.get("source") == CODE) != (source == CODE):
            continue
        events.append(e)
    return sorted(events, key=lambda e: e.get("ts", ""))


# --- events written by the engine ---------------------------------------------

_state = threading.local()
_written = set()          # (folder, workflow, intent, symbols) this process wrote


def _reset_engine_state():
    """Forget what this process wrote and how deep it is (tests only)."""
    _written.clear()
    _state.depth = 0


def _in_test():
    """Under pytest, or in a process a test started."""
    return "pytest" in sys.modules or bool(os.environ.get("PYTEST_CURRENT_TEST"))


def _engine_usage_dir(store_dir=None, usage_dir=None):
    """Where an engine event goes, or None when engine events are off.

    A path that was GIVEN always wins: the `usage_dir` argument, then
    USAGE_DIR_ENV. With none given the event goes to the `usage/` folder beside
    the store the call worked on (the repo root's, when run from there) — but
    never under pytest, never inside an eval workspace, and never into a folder
    that does not already exist. So the suite cannot reach the tracked log, and
    a copy of the repo writes to the copy.
    """
    if usage_dir is not None:
        return Path(usage_dir)
    env = os.environ.get(USAGE_DIR_ENV, "").strip()
    if env.lower() == "off":
        return None
    if env:
        return Path(env)
    if _in_test():
        return None
    root = Path(store_dir).parent if store_dir is not None else Path(".")
    if (root / EVAL_MARKER).exists():
        return None
    dest = root / "usage"
    return dest if dest.is_dir() else None


def _engine_user(dest):
    """The repo's git identity; the owner when there is none to read."""
    d = Path(dest)
    while not d.is_dir() and d != d.parent:
        d = d.parent
    return _git(d, "config", "user.name") or CANONICAL_USER


def _slug(value):
    return isinstance(value, str) and len(value) <= _SLUG_MAX and bool(_SLUG.fullmatch(value))


def engine_event(workflow, intent, *, outcome="ok", symbols=None, script=None,
                 store_dir=None, usage_dir=None, user=None, ts=None, turn=None):
    """Append one pattern-level event written by code. Returns it, or None.

    NEVER raises: a usage line is not worth a failed scan, ingest or readout,
    so anything that goes wrong here drops the event and returns None.

    `intent` and `outcome` are slugs from the caller's own fixed vocabulary
    ("scan", "find-trades"; "ok", "degraded", "error") — anything else is
    refused, which is what keeps free text, and so her figures, out. `symbols`
    are the tickers the ASK named, never the book. There is no friction field:
    naming what was missing is the model's job (`log_event`).

    One event per call: a repeat of the same workflow, intent and symbols in
    the same process is dropped. Where it writes: `_engine_usage_dir`.
    """
    try:
        dest = _engine_usage_dir(store_dir, usage_dir)
        if dest is None or not _slug(intent) or not _slug(outcome):
            return None
        workflow = workflow if workflow in WORKFLOWS else "other"
        tickers = []
        for s in (symbols or []):
            s = s.upper() if isinstance(s, str) else ""
            if _TICKER.fullmatch(s) and s not in tickers:
                tickers.append(s)
        tickers = tickers[:_MAX_SYMBOLS]
        key = (str(Path(dest).resolve()), workflow, intent, tuple(tickers))
        if key in _written:
            return None
        for field, val in (("intent", intent), ("outcome", outcome)):
            privacy.assert_clean(val, field, f"{workflow}/{intent}")
        record = {
            "ts": ts or _now_iso(),
            "user": _safe(user or _engine_user(dest)),
            "workflow": workflow,
            "intent": intent,
            "symbols": tickers,
            "scripts_used": [script] if isinstance(script, str) and _MODULE.fullmatch(script) else [],
            "outcome": outcome,
            "friction": "",
            "notes": "",
            "handled": "",
            "source": CODE,
        }
        record = _append(dest, record, turn)
        _written.add(key)
        return record
    except Exception:  # noqa: BLE001 — see the docstring: never into the caller
        return None


def engine_entry(workflow, intent, *, outcome=None, symbols=None, user=None):
    """Decorator for an engine entry point: one usage event per OUTERMOST call.

        @usagelog.engine_entry("discover", "scan")
        def run_scan(symbols, store_dir="store", ...):

    An entry point reached from inside another one writes nothing — the
    pre-market job runs the scan and renders it twice, and that is one event,
    the job's. The event is written when the call returns: outcome "ok", or
    "error" if it raised (the exception still propagates; its message is never
    logged). `outcome` may be a function of the result returning a slug, or
    None to write nothing (a weekend skip). `symbols` names the parameter that
    holds the tickers the ask is about. `user` fixes the identity for a job
    that runs with nobody there. `store_dir` is read from the call when the
    function has one. Nothing in here can fail the wrapped call.
    """
    def decorate(fn):
        script = getattr(fn, "__module__", None)
        if script == "__main__":        # run as a script: name the file instead
            code = getattr(fn, "__code__", None)
            script = Path(code.co_filename).stem if code else None

        def emit(args, kwargs, result, raised):
            try:
                what = "error" if raised else (outcome(result) if outcome else "ok")
                if what is None:
                    return
                bound = inspect.signature(fn).bind_partial(*args, **kwargs)
                bound.apply_defaults()
                given = bound.arguments
                engine_event(workflow, intent, outcome=what, script=script, user=user,
                             symbols=given.get(symbols) if symbols else None,
                             store_dir=given.get("store_dir"), usage_dir=given.get("usage_dir"))
            except Exception:  # noqa: BLE001 — bookkeeping never fails the call
                pass

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            depth = getattr(_state, "depth", 0)
            _state.depth = depth + 1
            result, raised = None, True
            try:
                result = fn(*args, **kwargs)
                raised = False
                return result
            finally:
                _state.depth = depth
                if depth == 0:
                    emit(args, kwargs, result, raised)
        return wrapper
    return decorate


# The weekly premium wrap is a standing rule with no
# mechanical trigger — a Friday wrap was once silently skipped while session
# attention went elsewhere, and nothing surfaced the miss for six days
# (QF-029). Wrap events are identified by convention: the word "wrap" in the
# intent field, which every wrap event carries.
WRAP_STALE_DAYS = 7


def wrap_is_stale(usage_dir, days=WRAP_STALE_DAYS, today=None):
    """Has the weekly premium wrap gone unlogged for more than `days` days?

    Returns {"stale": bool, "last_wrap": iso-date|None, "days_since": int|None}.
    No wrap event ever logged reads as stale (the rule exists, so absence is a
    miss, not a pass). Checked at the daily first-interaction point alongside
    scan_is_stale; a stale wrap joins that day's readout, never a scheduled task.
    """
    from datetime import date as _date
    ref = _date.fromisoformat(today) if isinstance(today, str) else (today or _date.today())
    last = None
    for e in read_events(usage_dir):
        if "wrap" in str(e.get("intent", "")).lower():
            ts = str(e.get("ts", ""))[:10]
            if ts:
                last = ts
    if last is None:
        return {"stale": True, "last_wrap": None, "days_since": None}
    days_since = (ref - _date.fromisoformat(last)).days
    return {"stale": days_since > days, "last_wrap": last, "days_since": days_since}


def _is_code(e):
    return e.get("source") == CODE


def _when(e):
    try:
        return datetime.fromisoformat(str(e.get("ts", "")).replace("Z", "+00:00"))
    except ValueError:
        return None


def _joins(group, e):
    """Does event `e` belong to the interaction `group` (same user, in order)?"""
    last = group[-1]
    try:
        gap = (_when(e) - _when(last)).total_seconds() / 60
    except TypeError:               # an unreadable timestamp joins nothing
        return False
    if gap > INTERACTION_GAP_MIN:
        return False
    stamped = bool(last.get("turn") and e.get("turn"))
    if stamped and last["turn"] != e["turn"]:
        return False                # a checkpoint ran between them
    if any(not _is_code(x) for x in group):
        # The interaction already has its model event. Another model event is
        # another interaction, as it always was. The model logs last, so an
        # engine event after it is the next interaction too — unless both carry
        # the same checkpoint stamp, which says no interaction ended between.
        return _is_code(e) and stamped
    return True


def interactions(events):
    """Group events (oldest first) into interactions: a list of event lists.

    An interaction is what one ask produced: the engine events of the calls it
    ran and at most one model event. Engine and model both writing about the
    same ask is ONE interaction — the case while the skill still has the model
    log every time. With model events only (every line before 2026-11-24) each
    event is its own group, so older counts do not move.
    """
    groups, open_group = [], {}
    for e in events:
        g = open_group.get(e.get("user"))
        if g is not None and _joins(g, e):
            g.append(e)
        else:
            g = [e]
            groups.append(g)
            open_group[e.get("user")] = g
    return groups


def _rank(workflow):
    return _WORKFLOW_RANK.index(workflow) if workflow in _WORKFLOW_RANK else len(_WORKFLOW_RANK)


def summarize(usage_dir, user=None):
    """Aggregate counts to spotlight patterns and friction for improvement.

    `total`, `by_user`, `by_workflow`, `by_intent` and `top_symbols` count
    INTERACTIONS (see `interactions`), not lines: an interaction the model
    logged is filed the way the model named it, whatever the engine also wrote;
    one only the engine wrote is filed under its nearest-the-ask workflow and
    each engine intent it ran. `events` and `by_source` are the raw line
    counts. Friction and every clean-decision figure read model events only —
    code has no opinion on how well an ask was served.
    """
    events = read_events(usage_dir, user)
    by_workflow, by_intent, by_symbol, by_user, by_handled = {}, {}, {}, {}, {}
    engine_calls, engine_not_ok = {}, {}
    frictions = []
    advise_tagged = advise_full = advise_total = 0
    advise_tag_seq = []          # chronological handled tags, for the window
    groups = interactions(events)
    code_only = 0
    for g in groups:
        lead = next((e for e in g if not _is_code(e)), None)
        if lead is not None:
            workflow, intents = lead["workflow"], [lead["intent"]]
            symbols = list(lead.get("symbols", []))
        else:
            code_only += 1
            workflow = min((e["workflow"] for e in g), key=_rank)
            intents = list(dict.fromkeys(e["intent"] for e in g))
            symbols = []
        for e in g:
            if _is_code(e):
                symbols += [s for s in e.get("symbols", []) if s not in symbols]
        by_workflow[workflow] = by_workflow.get(workflow, 0) + 1
        by_user[g[0]["user"]] = by_user.get(g[0]["user"], 0) + 1
        for i in intents:
            by_intent[i] = by_intent.get(i, 0) + 1
        for s in symbols:
            by_symbol[s] = by_symbol.get(s, 0) + 1
    for e in events:
        if _is_code(e):
            call = "{}/{}".format(e["workflow"], e["intent"])
            engine_calls[call] = engine_calls.get(call, 0) + 1
            if e.get("outcome") != "ok":
                bad = "{}:{}".format(call, e.get("outcome"))
                engine_not_ok[bad] = engine_not_ok.get(bad, 0) + 1
            continue
        if e.get("friction"):
            frictions.append({"ts": e["ts"], "intent": e["intent"], "friction": e["friction"]})
        h = e.get("handled")
        if e["workflow"] == "advise":
            advise_total += 1
        if h in HANDLED:
            by_handled[h] = by_handled.get(h, 0) + 1
            if e["workflow"] == "advise":
                advise_tagged += 1
                advise_full += h == "full"
                advise_tag_seq.append(h)
    n_code = sum(1 for e in events if _is_code(e))
    return {
        "total": len(groups),
        "events": len(events),
        "by_source": {"model": len(events) - n_code, CODE: n_code},
        "code_only_interactions": code_only,
        "engine_calls": engine_calls,
        "engine_not_ok": engine_not_ok,
        "by_user": by_user,
        "by_workflow": by_workflow,
        "by_intent": dict(sorted(by_intent.items(), key=lambda kv: -kv[1])),
        "top_symbols": dict(sorted(by_symbol.items(), key=lambda kv: -kv[1])),
        "frictions": frictions,
        "by_handled": by_handled,
        # North Star (reference/METRICS.md): share of handled-tagged advise
        # events that the gated path served end-to-end. None until tagged
        # events exist — legacy events are untagged, never counted as misses.
        "clean_decision_rate": round(advise_full / advise_tagged, 3) if advise_tagged else None,
        # Windowed view. The lifetime average is slow by construction: with 134
        # tagged events a single interaction moves it by ~0.006, so a sustained
        # bad run is invisible. METRICS.md specifies no window; this adds one.
        "recent_window": RECENT_WINDOW if len(advise_tag_seq) >= RECENT_WINDOW else None,
        "clean_decision_rate_recent": _recent_rate(advise_tag_seq),
        "clean_decision_regression": _is_regression(advise_tag_seq),
        # Untagged advise events leave the denominator entirely, so report both
        # the count and the alternative reading rather than hiding the gap.
        "advise_untagged": advise_total - advise_tagged,
        "clean_decision_rate_if_untagged_counted": (
            round(advise_full / advise_total, 3) if advise_total else None),
    }


def _recent_rate(seq):
    if len(seq) < RECENT_WINDOW:
        return None
    w = seq[-RECENT_WINDOW:]
    return round(sum(1 for h in w if h == "full") / len(w), 3)


def _is_regression(seq):
    """True when the recent window is materially worse than the TRAILING baseline.

    Baseline = the (up to) BASELINE_WINDOW tagged events immediately before the
    recent window — never the lifetime rate. The first version compared against
    lifetime INCLUDING the window, so a sustained bad regime dragged its own
    yardstick down and the flag self-extinguished (audit 2026-08-07, F-B9).
    A trailing baseline detects CHANGE against the recent past; the level
    itself stays visible via clean_decision_rate_recent. Baseline must hold at
    least 2x the window or the flag stays False rather than firing on noise.
    """
    recent = _recent_rate(seq)
    if recent is None:
        return False
    baseline = seq[-(RECENT_WINDOW + BASELINE_WINDOW):-RECENT_WINDOW]
    if len(baseline) < 2 * RECENT_WINDOW:
        return False
    base_rate = sum(1 for h in baseline if h == "full") / len(baseline)
    return base_rate - recent >= REGRESSION_DELTA
