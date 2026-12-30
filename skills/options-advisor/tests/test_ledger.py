"""Frozen forecast ledger (audit 2026-11-24, phase 2).

Doctrine under test: a proposal is recorded BEFORE its outcome, with exactly
the numbers that were stated, and can never be quietly revised afterwards.
So the ledger must (a) refuse a malformed record and say which field, never
filling in a number that was not given; (b) be append-only and tamper-evident;
(c) keep what she actually did in a separate file where the latest word wins.
All fixtures synthetic.
"""
import ast
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ledger

T0 = "2026-03-02T15:00:00Z"
SRC = Path(ledger.__file__)


def _row(**over):
    row = {"label": "A", "type": "call", "side": "short", "strike": 110.0,
           "expiry": "2026-03-20", "delta": 0.22, "p_itm": 0.20,
           "credit_est": 1.5, "credit_basis": "quote", "rent_ann_pct": 14.0}
    row.update(over)
    return row


def _rec(store, **over):
    kw = dict(kind="proposal", symbol="XYZ", structure="covered_call",
              rows=[_row()], made_at=T0)
    kw.update(over)
    return ledger.record_proposal(store, **kw)


def _lines(store, name):
    return (Path(store) / "ledger" / name).read_bytes().split(b"\n")[:-1]


# ---------------------------------------------------------------- recording

def test_record_returns_id_and_round_trips_the_stated_numbers(tmp_path):
    pid = _rec(tmp_path, default_label="A", skill_sha="abc123", model="m-1",
               gate={"verdict": "trade", "reasons": ["rent above floor"]},
               controls={"mechanical": _row(label="mech", strike=112.0),
                         "no_write": True},
               context={"regime": "calm"})
    assert pid == "20260302-XYZ-1"
    (p,) = ledger.read_proposals(tmp_path)
    assert p["proposal_id"] == pid
    assert p["made_at"] == T0
    assert p["kind"] == "proposal" and p["symbol"] == "XYZ"
    assert p["rows"][0]["p_itm"] == 0.20 and p["rows"][0]["credit_est"] == 1.5
    assert p["default_label"] == "A"
    assert p["gate"]["verdict"] == "trade"
    assert p["controls"]["mechanical"]["strike"] == 112.0
    assert p["controls"]["no_write"] is True
    assert p["skill_sha"] == "abc123" and p["model"] == "m-1"
    assert p["context"] == {"regime": "calm"}


def test_missing_numbers_stay_none_never_defaulted(tmp_path):
    _rec(tmp_path, rows=[{"label": "A", "type": "put", "side": "short",
                          "strike": 95, "expiry": "2026-03-20"}])
    row = ledger.read_proposals(tmp_path)[0]["rows"][0]
    for k in ("delta", "p_itm", "credit_est", "credit_basis", "rent_ann_pct"):
        assert row[k] is None, k


def test_ids_increment_per_day_and_symbol(tmp_path):
    assert _rec(tmp_path) == "20260302-XYZ-1"
    assert _rec(tmp_path) == "20260302-XYZ-2"
    assert _rec(tmp_path, symbol="ABC") == "20260302-ABC-1"
    assert _rec(tmp_path, made_at="2026-03-03T14:00:00Z") == "20260303-XYZ-1"
    assert _rec(tmp_path, made_at="2026-03-03T14:05:00Z") == "20260303-XYZ-2"


def test_made_at_defaults_to_now_in_utc(tmp_path):
    pid = ledger.record_proposal(tmp_path, kind="proposal", symbol="XYZ",
                                 structure="covered_call", rows=[_row()])
    p = ledger.read_proposals(tmp_path)[0]
    assert p["made_at"].endswith("Z")
    assert pid.startswith(p["made_at"][:10].replace("-", ""))


@pytest.mark.parametrize("over, field", [
    (dict(kind="idea"), "kind"),
    (dict(symbol=""), "symbol"),
    (dict(structure=None), "structure"),
    (dict(rows=[]), "rows"),
    (dict(rows="A"), "rows"),
    (dict(rows=[_row(label="")]), "label"),
    (dict(rows=[_row(), _row()]), "label"),                 # duplicate label
    (dict(rows=[_row(label="control:mechanical")]), "label"),  # reserved
    (dict(rows=[_row(type="straddle")]), "type"),
    (dict(rows=[_row(side="flat")]), "side"),
    (dict(rows=[_row(strike=None)]), "strike"),
    (dict(rows=[_row(strike="110")]), "strike"),
    (dict(rows=[_row(strike=-5)]), "strike"),
    (dict(rows=[_row(expiry="03/20/2026")]), "expiry"),
    (dict(rows=[_row(expiry="2026-02-30")]), "expiry"),
    (dict(rows=[_row(expiry=None)]), "expiry"),
    (dict(rows=[_row(delta="0.2")]), "delta"),
    (dict(rows=[_row(p_itm=1.2)]), "p_itm"),
    (dict(rows=[_row(p_itm=20)]), "p_itm"),                 # a percent, not 0..1
    (dict(rows=[_row(p_itm=True)]), "p_itm"),
    (dict(rows=[_row(credit_est=float("nan"))]), "credit_est"),
    (dict(rows=[_row(credit_est=-1.0)]), "credit_est"),
    (dict(rows=[_row(credit_basis="guess")]), "credit_basis"),
    (dict(rows=[_row(credit_basis=None)]), "credit_basis"),  # a number with no basis
    (dict(rows=[_row(rent_ann_pct="14%")]), "rent_ann_pct"),
    (dict(rows=[_row(p_itmm=0.2)]), "p_itmm"),              # typo must not vanish
    (dict(default_label="Z"), "default_label"),
    (dict(gate={"verdict": "maybe", "reasons": []}), "verdict"),
    (dict(gate={"verdict": "trade", "reasons": "ok"}), "reasons"),
    (dict(gate={"verdict": "trade"}), "reasons"),
    (dict(kind="gate_reject", gate={"verdict": "trade", "reasons": []}), "verdict"),
    (dict(controls={"mechanical": _row(strike=None)}), "strike"),
    (dict(controls={"no_write": "yes"}), "no_write"),
    (dict(controls={"benchmark": 1}), "benchmark"),
    (dict(made_at="yesterday"), "made_at"),
    (dict(made_at="2026-03-02T15:00:00"), "made_at"),       # no zone = not UTC
    (dict(made_at="2026-03-02T10:00:00-05:00"), "made_at"),
    (dict(context=["not", "a", "dict"]), "context"),
    (dict(skill_sha=123), "skill_sha"),
])
def test_validation_failure_names_the_field(tmp_path, over, field):
    with pytest.raises(ValueError) as e:
        _rec(tmp_path, **over)
    assert field in str(e.value)
    assert ledger.read_proposals(tmp_path) == []      # nothing half-written


def test_a_shares_row_needs_no_strike_or_expiry(tmp_path):
    _rec(tmp_path, rows=[_row(), {"label": "stock", "type": "shares",
                                  "side": "long"}])
    assert ledger.read_proposals(tmp_path)[0]["rows"][1]["strike"] is None


def test_ruling_takes_one_row_with_label_ref_price_and_review_date(tmp_path):
    pid = _rec(tmp_path, kind="ruling", structure="short_call",
               rows=[{"label": "hold", "ref_price": 101.5,
                      "review_date": "2026-03-16"}])
    row = ledger.read_proposals(tmp_path)[0]["rows"][0]
    assert pid == "20260302-XYZ-1"
    assert row["label"] == "hold" and row["ref_price"] == 101.5
    assert row["review_date"] == "2026-03-16"


@pytest.mark.parametrize("rows, field", [
    ([{"label": "wait", "ref_price": 100.0}], "label"),
    ([{"label": "hold"}], "ref_price"),
    ([{"label": "hold", "ref_price": 0}], "ref_price"),
    ([{"label": "hold", "ref_price": 100.0, "review_date": "soon"}], "review_date"),
    ([{"label": "hold", "ref_price": 100.0, "ref_kind": "vibes"}], "ref_kind"),
    ([{"label": "hold", "ref_price": 100.0},
      {"label": "exit", "ref_price": 100.0}], "rows"),
])
def test_ruling_validation_names_the_field(tmp_path, rows, field):
    with pytest.raises(ValueError) as e:
        _rec(tmp_path, kind="ruling", rows=rows)
    assert field in str(e.value)


def test_backdating_behind_the_last_recorded_line_is_refused(tmp_path):
    """A forecast written today and stamped last week was never frozen."""
    _rec(tmp_path, made_at="2026-03-05T15:00:00Z")
    with pytest.raises(ValueError) as e:
        _rec(tmp_path, made_at="2026-03-04T15:00:00Z")
    assert "made_at" in str(e.value)
    assert len(ledger.read_proposals(tmp_path)) == 1


# ------------------------------------------------------------ tamper-evidence

def test_chain_links_each_line_to_the_exact_bytes_before_it(tmp_path):
    import hashlib
    for _ in range(3):
        _rec(tmp_path)
    lines = _lines(tmp_path, "proposals.jsonl")
    recs = [json.loads(b) for b in lines]
    assert recs[0]["prev"] == ""
    assert recs[1]["prev"] == hashlib.sha256(lines[0]).hexdigest()
    assert recs[2]["prev"] == hashlib.sha256(lines[1]).hexdigest()
    assert ledger.verify_chain(tmp_path) == []


def test_verify_chain_on_an_empty_store_is_clean(tmp_path):
    assert ledger.verify_chain(tmp_path) == []


def test_chain_detects_a_modified_line(tmp_path):
    for _ in range(3):
        _rec(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    lines = path.read_bytes().split(b"\n")
    lines[1] = lines[1].replace(b'"p_itm": 0.2', b'"p_itm": 0.4')
    assert b"0.4" in lines[1]
    path.write_bytes(b"\n".join(lines))
    problems = ledger.verify_chain(tmp_path)
    assert problems
    assert all(p["file"] == "proposals.jsonl" for p in problems)
    assert 2 in {p["line"] for p in problems}


def test_chain_detects_a_modified_last_line(tmp_path):
    """The newest forecast is the likeliest one to be 'corrected' afterwards,
    and nothing chains to it yet — each line also carries its own digest."""
    for _ in range(2):
        _rec(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    data = path.read_bytes()
    head, last = data.rstrip(b"\n").rsplit(b"\n", 1)
    path.write_bytes(head + b"\n" + last.replace(b'"strike": 110.0',
                                                 b'"strike": 120.0') + b"\n")
    assert [p["line"] for p in ledger.verify_chain(tmp_path)] == [2]


def test_chain_detects_a_deleted_line(tmp_path):
    for _ in range(4):
        _rec(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    lines = path.read_bytes().split(b"\n")
    del lines[1]                                  # line 2 of the file removed
    path.write_bytes(b"\n".join(lines))
    problems = ledger.verify_chain(tmp_path)
    assert [p["line"] for p in problems] == [2]
    assert "deleted" in problems[0]["problem"]


def test_chain_reports_a_line_that_is_not_json(tmp_path):
    _rec(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    path.write_bytes(path.read_bytes() + b"not json\n")
    problems = ledger.verify_chain(tmp_path)
    assert [p["line"] for p in problems] == [2]
    assert len(ledger.read_proposals(tmp_path)) == 1   # reader survives it


def test_chain_reports_a_resolution_whose_proposal_is_gone(tmp_path):
    """Deleting the newest proposal breaks no hash link; the orphan it leaves
    behind in the resolutions file is the evidence."""
    _rec(tmp_path)
    pid = _rec(tmp_path)
    ledger.record_resolution(tmp_path, pid, "declined", at=T0)
    path = tmp_path / "ledger" / "proposals.jsonl"
    first = path.read_bytes().split(b"\n")[0]
    path.write_bytes(first + b"\n")
    problems = ledger.verify_chain(tmp_path)
    assert [(p["file"], p["line"]) for p in problems] == [("resolutions.jsonl", 1)]
    assert pid in problems[0]["problem"]


def write_calls(src, allow_append):
    """Every way a module's source could rewrite, truncate, move or delete a
    file (and, when `allow_append` is False, write at all). Shared with the
    scorer and scoreboard tests."""
    ok_modes = ("r", "rb", "a", "ab") if allow_append else ("r", "rb")
    banned_attrs = {"write_text", "write_bytes", "truncate", "unlink",
                    "rename", "remove", "rmtree", "rmdir", "touch"}
    if not allow_append:
        banned_attrs |= {"write", "writelines", "mkdir", "makedirs"}
    bad = []
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + [getattr(node, "module", "")]
            if "shutil" in names or "tempfile" in names:
                bad.append(f"line {node.lineno}: imports {names}")
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        name = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
        if name == "open":
            mode = node.args[1] if len(node.args) > 1 else next(
                (k.value for k in node.keywords if k.arg == "mode"), None)
            if isinstance(f, ast.Attribute) and len(node.args) == 1:
                mode = node.args[0]              # Path.open(mode)
            literal = mode.value if isinstance(mode, ast.Constant) else (
                "r" if mode is None else "<dynamic>")
            if literal not in ok_modes:
                bad.append(f"line {node.lineno}: open mode {literal!r}")
        if name in banned_attrs:
            bad.append(f"line {node.lineno}: {name}()")
        if (name == "replace" and isinstance(f, ast.Attribute)
                and isinstance(f.value, ast.Name) and f.value.id == "os"):
            bad.append(f"line {node.lineno}: os.replace()")
    if re.search(r"""open\s*\([^)]*["'](w|x|r\+|a\+)""", src):
        bad.append("an open() call with a truncating or read-write mode")
    if "O_TRUNC" in src or "O_WRONLY" in src or "O_RDWR" in src:
        bad.append("a low-level os.open write flag")
    return bad


def test_source_never_opens_a_ledger_file_for_rewrite():
    """Fails if anyone adds open(..., "w"), write_text, truncate, a rename or
    a delete to the module — append and read are the only modes it may use."""
    assert write_calls(SRC.read_text(), allow_append=True) == []


@pytest.mark.parametrize("planted", [
    'open(path, "w")', "open(path, 'wb')", 'open(path, mode="w")',
    'path.open("w")', 'open(path, "r+")', "open(path, mode)",
    'path.write_text("x")', "path.unlink()", "os.replace(a, b)",
    "os.truncate(path, 0)", "import shutil",
])
def test_the_source_scan_has_teeth(planted):
    assert write_calls(f"import os\n{planted}\n", allow_append=True)


def test_the_source_scan_can_also_forbid_appending():
    assert write_calls('open(p, "ab")\n', allow_append=True) == []
    assert write_calls('open(p, "ab")\n', allow_append=False)
    assert write_calls("f.write(b'x')\n", allow_append=False)
    assert write_calls('open(p, "rb")\n', allow_append=False) == []


def test_recording_only_ever_grows_the_file(tmp_path):
    _rec(tmp_path)
    path = tmp_path / "ledger" / "proposals.jsonl"
    before = path.read_bytes()
    _rec(tmp_path)
    assert path.read_bytes().startswith(before)


# --------------------------------------------------------------- resolutions

def test_resolution_requires_a_known_proposal(tmp_path):
    _rec(tmp_path)
    with pytest.raises(ValueError) as e:
        ledger.record_resolution(tmp_path, "20260302-XYZ-9", "declined", at=T0)
    assert "proposal_id" in str(e.value)
    assert ledger.read_resolutions(tmp_path) == []


@pytest.mark.parametrize("status, kw, field", [
    ("accepted", {}, "status"),
    ("followed", {}, "label"),                       # which row did she take?
    ("followed", {"label": "Z"}, "label"),
    ("followed", {"label": "A", "fill": {"price": "1.4"}}, "price"),
    ("followed", {"label": "A", "fill": {"date": "3/2"}}, "date"),
    ("followed", {"label": "A", "fill": {"quantity": 1.5}}, "quantity"),
    ("followed", {"label": "A", "fill": {"px": 1.4}}, "px"),
    ("declined", {"at": "today"}, "at"),
])
def test_resolution_validation_names_the_field(tmp_path, status, kw, field):
    pid = _rec(tmp_path)
    kw.setdefault("at", T0)
    with pytest.raises(ValueError) as e:
        ledger.record_resolution(tmp_path, pid, status, **kw)
    assert field in str(e.value)


def test_latest_resolution_wins_and_history_is_kept(tmp_path):
    pid = _rec(tmp_path)
    other = _rec(tmp_path)
    assert ledger.status_of(tmp_path, pid) == "unresolved"
    ledger.record_resolution(tmp_path, pid, "declined",
                             at="2026-03-02T16:00:00Z")
    assert ledger.status_of(tmp_path, pid) == "declined"
    ledger.record_resolution(tmp_path, pid, "followed", label="A",
                             fill={"price": 1.45, "quantity": 2,
                                   "date": "2026-03-03"},
                             at="2026-03-03T15:00:00Z")
    assert ledger.status_of(tmp_path, pid) == "followed"
    assert ledger.status_of(tmp_path, other) == "unresolved"
    history = ledger.read_resolutions(tmp_path)
    assert [r["status"] for r in history] == ["declined", "followed"]
    latest = ledger.latest_resolutions(tmp_path)
    assert latest[pid]["label"] == "A"
    assert latest[pid]["fill"] == {"price": 1.45, "quantity": 2,
                                   "date": "2026-03-03"}
    assert other not in latest
    assert ledger.verify_chain(tmp_path) == []


def test_status_of_an_unknown_proposal_raises(tmp_path):
    _rec(tmp_path)
    with pytest.raises(ValueError):
        ledger.status_of(tmp_path, "20260302-NOPE-1")


def test_resolutions_are_chained_too(tmp_path):
    pid = _rec(tmp_path)
    for s in ("declined", "expired_unacted", "overridden"):
        ledger.record_resolution(tmp_path, pid, s, at=T0)
    path = tmp_path / "ledger" / "resolutions.jsonl"
    lines = path.read_bytes().split(b"\n")
    lines[0] = lines[0].replace(b"declined", b"modified")
    path.write_bytes(b"\n".join(lines))
    problems = ledger.verify_chain(tmp_path)
    assert problems and all(p["file"] == "resolutions.jsonl" for p in problems)
    assert 1 in {p["line"] for p in problems}


def test_everything_lands_under_store_ledger_only(tmp_path, monkeypatch):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    store = tmp_path / "store"
    pid = _rec(store)
    ledger.record_resolution(store, pid, "followed", label="A", at=T0)
    ledger.read_proposals(store)
    ledger.verify_chain(store)
    files = sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*")
                   if p.is_file())
    assert files == ["store/ledger/proposals.jsonl",
                     "store/ledger/resolutions.jsonl"]
