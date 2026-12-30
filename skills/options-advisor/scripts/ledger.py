"""Frozen forecast ledger (audit 2026-11-24, phase 2).

The audit found the system could not say whether its advice — or its
rejections — were any good, because a proposal existed only as chat prose:
there was nothing to score, and nothing to stop a remembered forecast from
drifting toward what later happened. This module is the fix's first third.
Every proposal, ruling, gate rejection and passed-over search candidate is
written down BEFORE its outcome, with exactly the numbers that were stated,
into an append-only file. `scorer.py` writes outcomes to a separate file
later; `scoreboard.py` only reads. Three rules follow from the purpose:

* **Nothing is filled in.** A number that was not stated is stored as None
  and stays None (CLAUDE.md rule 3). Validation is strict and names the bad
  field, so a typo'd key cannot silently drop a forecast.
* **Nothing is revised.** Files are only ever appended to or read. Each line
  carries `prev` (sha256 of the previous line's exact bytes, "" for the
  first) and `sha` (digest of its own content), so a rewritten line is
  reported at its own line number and a deleted line at the position it left.
  Not detectable from the hashes alone: removal of the newest line(s) of a
  file — `verify_chain` catches that only when a resolution or outcome still
  refers to the missing proposal. This is evidence against quiet edits, not a
  defence against someone who recomputes the whole chain.
* **Nothing is backdated.** `made_at` may not precede the last recorded
  proposal's, so a forecast written after the fact cannot be stamped earlier.

Files, all under `<store_dir>/ledger/` (gitignored — the only place dollar
figures may live): `proposals.jsonl`, `resolutions.jsonl` (what she did; the
latest line per proposal wins on read), `outcomes.jsonl` (scorer's).

Advice-only: this records what was SAID. It never places or simulates a trade.
"""
import hashlib
import json
import math
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path

PROPOSALS = "proposals.jsonl"
RESOLUTIONS = "resolutions.jsonl"
OUTCOMES = "outcomes.jsonl"
FILES = (PROPOSALS, RESOLUTIONS, OUTCOMES)

KINDS = ("proposal", "ruling", "gate_reject", "search_candidate")
STATUSES = ("followed", "modified", "declined", "overridden", "expired_unacted")
ROW_TYPES = ("call", "put", "shares")
SIDES = ("short", "long")
CREDIT_BASES = ("delayed", "model", "quote", "stated")
RULING_LABELS = ("hold", "exit", "roll", "close")
REF_KINDS = ("underlying", "option")
GATE_VERDICTS = ("trade", "modify", "reject")
CONTROL_PREFIX = "control:"
MECHANICAL_LABEL = CONTROL_PREFIX + "mechanical"

_ROW_KEYS = ("label", "type", "side", "strike", "expiry", "delta", "p_itm",
             "credit_est", "credit_basis", "rent_ann_pct")
_RULING_KEYS = ("label", "ref_price", "review_date", "ref_kind",
                "type", "side", "strike", "expiry")
_SYMBOL = re.compile(r"^[A-Z][A-Z0-9.\-]{0,11}$")


def ledger_dir(store_dir):
    return Path(store_dir) / "ledger"


# ------------------------------------------------------------- field checks

def _bad(field, why, got):
    return ValueError(f"{field}: {why} (got {got!r})")


def _number(v, field, lo=None, hi=None, positive=False):
    """A real, finite number — never a bool, a string, or a NaN."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise _bad(field, "must be a number", v)
    if positive and v <= 0:
        raise _bad(field, "must be greater than zero", v)
    if lo is not None and v < lo:
        raise _bad(field, f"must be at least {lo}", v)
    if hi is not None and v > hi:
        raise _bad(field, f"must be at most {hi}", v)
    return v


def _opt_number(v, field, **kw):
    return None if v is None else _number(v, field, **kw)


def _iso_date(v, field):
    if not isinstance(v, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", v):
        raise _bad(field, "must be a YYYY-MM-DD date", v)
    try:
        date.fromisoformat(v)
    except ValueError:
        raise _bad(field, "is not a real calendar date", v)
    return v


def _choice(v, field, allowed):
    if v not in allowed:
        raise _bad(field, f"must be one of {list(allowed)}", v)
    return v


def _text(v, field):
    if not isinstance(v, str) or not v.strip():
        raise _bad(field, "must be a non-empty string", v)
    return v.strip()


def _opt_text(v, field):
    return None if v is None else _text(v, field)


def _utc_stamp(v, field):
    """Normalise an ISO-8601 UTC timestamp to YYYY-MM-DDTHH:MM:SSZ.

    A timestamp with no zone, or any zone but UTC, is refused rather than
    converted: the freeze check compares dates, and a silently shifted date
    is exactly the error it exists to catch.
    """
    if v is None:
        dt = datetime.now(timezone.utc)
    else:
        if not isinstance(v, str):
            raise _bad(field, "must be an ISO-8601 UTC timestamp", v)
        try:
            dt = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
        except ValueError:
            raise _bad(field, "must be an ISO-8601 UTC timestamp", v)
        if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0:
            raise _bad(field, "must be in UTC (end it with Z)", v)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _unknown_keys(d, allowed, where):
    for k in d:
        if k not in allowed:
            raise ValueError(f"{where}.{k}: unknown field — allowed are "
                             f"{list(allowed)}")


def _option_row(row, where, label_required=True):
    """Validate one option/shares row; absent optional numbers stay None."""
    if not isinstance(row, dict):
        raise _bad(where, "must be a dict", row)
    _unknown_keys(row, _ROW_KEYS, where)
    out = dict.fromkeys(_ROW_KEYS)
    if label_required or row.get("label") is not None:
        out["label"] = _text(row.get("label"), f"{where}.label")
    out["type"] = _choice(row.get("type"), f"{where}.type", ROW_TYPES)
    out["side"] = _choice(row.get("side"), f"{where}.side", SIDES)
    if out["type"] == "shares":
        out["strike"] = _opt_number(row.get("strike"), f"{where}.strike",
                                    positive=True)
        if row.get("expiry") is not None:
            out["expiry"] = _iso_date(row["expiry"], f"{where}.expiry")
    else:
        out["strike"] = _number(row.get("strike"), f"{where}.strike",
                                positive=True)
        out["expiry"] = _iso_date(row.get("expiry"), f"{where}.expiry")
    out["delta"] = _opt_number(row.get("delta"), f"{where}.delta", lo=-1, hi=1)
    out["p_itm"] = _opt_number(row.get("p_itm"), f"{where}.p_itm", lo=0, hi=1)
    out["credit_est"] = _opt_number(row.get("credit_est"),
                                    f"{where}.credit_est", lo=0)
    if row.get("credit_basis") is not None:
        out["credit_basis"] = _choice(row["credit_basis"],
                                      f"{where}.credit_basis", CREDIT_BASES)
    elif out["credit_est"] is not None:
        # A price with no stated provenance is how a guess gets laundered.
        raise _bad(f"{where}.credit_basis", "is required when credit_est is "
                   f"given — one of {list(CREDIT_BASES)}", None)
    out["rent_ann_pct"] = _opt_number(row.get("rent_ann_pct"),
                                      f"{where}.rent_ann_pct")
    return out


def _ruling_row(row, where):
    if not isinstance(row, dict):
        raise _bad(where, "must be a dict", row)
    _unknown_keys(row, _RULING_KEYS, where)
    out = dict.fromkeys(_RULING_KEYS)
    out["label"] = _choice(row.get("label"), f"{where}.label", RULING_LABELS)
    out["ref_price"] = _number(row.get("ref_price"), f"{where}.ref_price",
                               positive=True)
    if row.get("review_date") is not None:
        out["review_date"] = _iso_date(row["review_date"], f"{where}.review_date")
    if row.get("ref_kind") is not None:
        out["ref_kind"] = _choice(row["ref_kind"], f"{where}.ref_kind", REF_KINDS)
    if row.get("type") is not None:
        out["type"] = _choice(row["type"], f"{where}.type", ROW_TYPES)
    if row.get("side") is not None:
        out["side"] = _choice(row["side"], f"{where}.side", SIDES)
    out["strike"] = _opt_number(row.get("strike"), f"{where}.strike",
                                positive=True)
    if row.get("expiry") is not None:
        out["expiry"] = _iso_date(row["expiry"], f"{where}.expiry")
    return out


def _rows(kind, rows):
    if not isinstance(rows, list) or not rows:
        raise _bad("rows", "must be a non-empty list of dicts", rows)
    if kind == "ruling":
        if len(rows) != 1:
            raise _bad("rows", "a ruling holds exactly one row", len(rows))
        return [_ruling_row(rows[0], "rows[0]")]
    out, seen = [], set()
    for i, row in enumerate(rows):
        r = _option_row(row, f"rows[{i}]")
        if r["label"].startswith(CONTROL_PREFIX):
            raise _bad(f"rows[{i}].label", f"'{CONTROL_PREFIX}' is reserved "
                       "for control rows", r["label"])
        if r["label"] in seen:
            raise _bad(f"rows[{i}].label", "duplicate label within the "
                       "proposal", r["label"])
        seen.add(r["label"])
        out.append(r)
    return out


def _gate(kind, gate):
    if gate is None:
        return None
    if not isinstance(gate, dict):
        raise _bad("gate", "must be a dict", gate)
    _unknown_keys(gate, ("verdict", "reasons"), "gate")
    verdict = _choice(gate.get("verdict"), "gate.verdict", GATE_VERDICTS)
    if kind == "gate_reject" and verdict != "reject":
        raise _bad("gate.verdict", "kind 'gate_reject' needs verdict "
                   "'reject'", verdict)
    reasons = gate.get("reasons")
    if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
        raise _bad("gate.reasons", "must be a list of strings", reasons)
    return {"verdict": verdict, "reasons": list(reasons)}


def _controls(controls):
    if controls is None:
        return None
    if not isinstance(controls, dict):
        raise _bad("controls", "must be a dict", controls)
    _unknown_keys(controls, ("mechanical", "no_write"), "controls")
    out = {"mechanical": None, "no_write": None}
    if controls.get("mechanical") is not None:
        out["mechanical"] = _option_row(controls["mechanical"],
                                        "controls.mechanical",
                                        label_required=False)
    if controls.get("no_write") is not None:
        if not isinstance(controls["no_write"], bool):
            raise _bad("controls.no_write", "must be true or false",
                       controls["no_write"])
        out["no_write"] = controls["no_write"]
    return out


# ------------------------------------------------------------ the hash chain

def _raw_lines(path):
    """The file's lines as exact bytes, plus whether the last one is torn."""
    if not path.exists():
        return [], False
    with open(path, "rb") as f:
        data = f.read()
    if not data:
        return [], False
    torn = not data.endswith(b"\n")
    parts = data.split(b"\n")
    return (parts if torn else parts[:-1]), torn


def _digest(body):
    return hashlib.sha256(
        json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def _parse(raw):
    try:
        rec = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    return rec if isinstance(rec, dict) else None


def append(store_dir, filename, record):
    """Append one chained line to a ledger file and return it as stored.

    The only write path in the ledger: one append-mode write of one complete
    line. Used by `record_proposal`, `record_resolution` and the scorer.
    """
    if filename not in FILES:
        raise _bad("filename", f"must be one of {list(FILES)}", filename)
    d = ledger_dir(store_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / filename
    lines, torn = _raw_lines(path)
    body = dict(record)
    body.pop("sha", None)
    body["prev"] = hashlib.sha256(lines[-1]).hexdigest() if lines else ""
    body["sha"] = _digest({k: v for k, v in body.items() if k != "sha"})
    line = json.dumps(body, sort_keys=True).encode("utf-8") + b"\n"
    with open(path, "ab") as f:
        # A torn last line (a crash mid-append) is closed off, not merged
        # into: it stays visible to verify_chain as its own broken line.
        f.write((b"\n" if torn else b"") + line)
        f.flush()
        os.fsync(f.fileno())
    return body


def _read(store_dir, filename):
    """Parsed records in file order. An unreadable line is skipped here and
    reported by `verify_chain`, so one bad line cannot blind the scoreboard."""
    lines, _ = _raw_lines(ledger_dir(store_dir) / filename)
    return [rec for rec in map(_parse, lines) if rec is not None]


def _problem(filename, n, text):
    return {"file": filename, "line": n, "problem": text}


def verify_chain(store_dir):
    """Every integrity problem in the ledger files; an empty list when intact.

    Each problem is {file, line, problem}. A rewritten line is reported at its
    own number; a deleted line at the position it used to hold.
    """
    problems = []
    known_ids = set()
    for filename in FILES:
        lines, torn = _raw_lines(ledger_dir(store_dir) / filename)
        prev_ok = True
        for n, raw in enumerate(lines, start=1):
            rec = _parse(raw)
            if rec is None:
                why = ("is incomplete — the write was cut off"
                       if torn and n == len(lines) else "is not a valid record")
                problems.append(_problem(filename, n, f"line {n} {why}"))
                prev_ok = False
                continue
            intact = rec.get("sha") == _digest(
                {k: v for k, v in rec.items() if k != "sha"})
            if not intact:
                problems.append(_problem(
                    filename, n, f"line {n} was rewritten after it was "
                    "recorded (its content no longer matches its digest)"))
            expected = hashlib.sha256(lines[n - 2]).hexdigest() if n > 1 else ""
            if rec.get("prev") != expected and prev_ok:
                # The line before is intact, so the break is a missing (or
                # inserted) line, not an edit to the one before.
                where = ("before line 1" if n == 1
                         else f"between lines {n - 1} and {n}")
                problems.append(_problem(
                    filename, n, f"a line was deleted or inserted {where} "
                    f"(line {n} no longer links to the line before it)"))
            prev_ok = intact
            pid = rec.get("proposal_id")
            if filename == PROPOSALS:
                known_ids.add(pid)
            elif pid not in known_ids:
                problems.append(_problem(
                    filename, n, f"line {n} refers to proposal {pid}, which "
                    f"is no longer in {PROPOSALS} (deleted?)"))
    return problems


# ---------------------------------------------------------------- proposals

def read_proposals(store_dir):
    return _read(store_dir, PROPOSALS)


def read_outcomes(store_dir):
    """The scorer's rows, oldest first. Written only by `scorer.py`."""
    return _read(store_dir, OUTCOMES)


def record_proposal(store_dir, *, kind, symbol, structure, rows,
                    default_label=None, gate=None, controls=None,
                    skill_sha=None, model=None, made_at=None, context=None):
    """Freeze one proposal and return its id, `<YYYYMMDD>-<SYMBOL>-<n>`.

    Raises ValueError naming the bad field; nothing is written on failure.
    `made_at` is injected in tests and defaults to the present moment (UTC).
    """
    kind = _choice(kind, "kind", KINDS)
    symbol = _text(symbol, "symbol").upper()
    if not _SYMBOL.match(symbol):
        raise _bad("symbol", "must be a ticker", symbol)
    structure = _text(structure, "structure")
    clean_rows = _rows(kind, rows)
    labels = [r["label"] for r in clean_rows]
    if default_label is not None and default_label not in labels:
        raise _bad("default_label", f"must be one of the row labels {labels}",
                   default_label)
    clean_gate = _gate(kind, gate)
    clean_controls = _controls(controls)
    skill_sha = _opt_text(skill_sha, "skill_sha")
    model = _opt_text(model, "model")
    if context is not None:
        if not isinstance(context, dict):
            raise _bad("context", "must be a dict", context)
        try:
            context = json.loads(json.dumps(context))
        except (TypeError, ValueError):
            raise _bad("context", "must be JSON-serialisable", context)
    stamp = _utc_stamp(made_at, "made_at")

    existing = read_proposals(store_dir)
    if existing and stamp < str(existing[-1].get("made_at", "")):
        raise _bad("made_at", "is earlier than the last recorded proposal "
                   f"({existing[-1].get('made_at')}) — forecasts are recorded in "
                   "order, never backdated", stamp)
    prefix = f"{stamp[:10].replace('-', '')}-{symbol}-"
    taken = [int(p["proposal_id"][len(prefix):]) for p in existing
             if str(p.get("proposal_id", "")).startswith(prefix)
             and p["proposal_id"][len(prefix):].isdigit()]
    proposal_id = f"{prefix}{max(taken, default=0) + 1}"

    append(store_dir, PROPOSALS, {
        "proposal_id": proposal_id, "made_at": stamp, "kind": kind,
        "symbol": symbol, "structure": structure, "rows": clean_rows,
        "default_label": default_label, "gate": clean_gate,
        "controls": clean_controls, "skill_sha": skill_sha, "model": model,
        "context": context,
    })
    return proposal_id


# -------------------------------------------------------------- resolutions

def read_resolutions(store_dir):
    """Every resolution ever recorded, oldest first (the full history)."""
    return _read(store_dir, RESOLUTIONS)


def latest_resolutions(store_dir):
    """{proposal_id: its most recent resolution} — the latest word wins."""
    latest = {}
    for r in read_resolutions(store_dir):
        latest[r.get("proposal_id")] = r
    return latest


def _find(store_dir, proposal_id):
    for p in read_proposals(store_dir):
        if p.get("proposal_id") == proposal_id:
            return p
    raise _bad("proposal_id", "no such proposal in the ledger", proposal_id)


def status_of(store_dir, proposal_id):
    """Her latest recorded response to a proposal, or "unresolved"."""
    _find(store_dir, proposal_id)
    r = latest_resolutions(store_dir).get(proposal_id)
    return r["status"] if r else "unresolved"


def _fill(fill):
    if fill is None:
        return None
    if not isinstance(fill, dict):
        raise _bad("fill", "must be a dict", fill)
    _unknown_keys(fill, ("price", "quantity", "date"), "fill")
    out = {"price": _opt_number(fill.get("price"), "fill.price", lo=0),
           "quantity": None, "date": None}
    q = fill.get("quantity")
    if q is not None:
        if isinstance(q, bool) or not isinstance(q, int) or q <= 0:
            raise _bad("fill.quantity", "must be a positive whole number", q)
        out["quantity"] = q
    if fill.get("date") is not None:
        out["date"] = _iso_date(fill["date"], "fill.date")
    return out


def record_resolution(store_dir, proposal_id, status, *, label=None,
                      fill=None, at=None):
    """Record what she did with a proposal. Appends; never edits the proposal.

    `label` says which row she took and is required for "followed". A later
    call for the same proposal supersedes this one on read; both are kept.
    """
    proposal = _find(store_dir, proposal_id)
    status = _choice(status, "status", STATUSES)
    labels = [r["label"] for r in proposal.get("rows", [])]
    if status == "followed" and label is None:
        raise _bad("label", f"is required for 'followed' — one of {labels}",
                   label)
    if label is not None and label not in labels:
        raise _bad("label", f"must be one of the proposal's row labels "
                   f"{labels}", label)
    clean_fill = _fill(fill)
    stamp = _utc_stamp(at, "at")
    return append(store_dir, RESOLUTIONS, {
        "proposal_id": proposal_id, "status": status, "label": label,
        "fill": clean_fill, "at": stamp,
    })
