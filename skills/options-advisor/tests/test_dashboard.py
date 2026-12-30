"""Local P&L / income / net-worth dashboard (build 2026-09-04).

The dashboard is the RENDERING SURFACE of the net-worth + realized-income
monitor (PORTFOLIO.md) and inherits its HARD RULE: a measuring stick, never a
sizing input. It is a pure reader of store/ and memory/ that writes two files,
store/dashboard/index.html and its model.json sidecar, and never fetches anything.

Every figure below is SYNTHETIC (privacy: no real account values in tests).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from datastore import save_position, save_snapshot
import dashboard

TODAY = "2026-09-04"
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dashboard.py"


# ------------------------------------------------------------------ fixtures

def _opt(broker, sym, typ, strike, exp, side, qty, **ov):
    rec = {
        "broker": broker, "symbol": sym, "instrument": "option",
        "quantity": qty, "as_of": TODAY,
        "option": {"type": typ, "strike": float(strike), "expiration": exp,
                   "side": side},
    }
    rec.update(ov)
    return rec


def _eq(broker, sym, qty, **ov):
    rec = {"broker": broker, "symbol": sym, "instrument": "equity",
           "quantity": qty, "as_of": TODAY}
    rec.update(ov)
    return rec


def _snap(broker, as_of, value, **ov):
    rec = {"record_type": "snapshot", "broker": broker, "as_of": as_of,
           "total_value": float(value), "source": "stated"}
    rec.update(ov)
    return rec


def _fact(memory_dir, name, body):
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: synthetic test fact\n"
        f"type: parameter\nsource: stated\ncreated: {TODAY}\n"
        f"updated: {TODAY}\n---\n\n{body}\n")


@pytest.fixture
def synthetic(tmp_path):
    """A small two-broker book with one PMCC pair, one short put, closes,
    aligned + unaligned snapshots, a minimal scan stamp and the params fact."""
    store = tmp_path / "store"
    memory = tmp_path / "memory"
    store.mkdir()

    # --- OPEN legs -------------------------------------------------------
    # PMCC pair at robinhood: long call (LEAP) + short call on NVDA.
    save_position(_opt("robinhood", "NVDA", "call", 100, "2027-01-15", "long", 1,
                       cost_basis=3000.0, mark=3600.0), store)
    save_position(_opt("robinhood", "NVDA", "call", 150, "2026-09-24", "short", 1,
                       cost_basis=-300.0, mark=200.0), store)     # 0.67x credit
    # Short put at robinhood, mark well past the 1.5x line.
    save_position(_opt("robinhood", "AMD", "put", 80, "2026-10-19", "short", 1,
                       cost_basis=250.0, mark=450.0), store)      # 1.80x credit
    # Tradestation: stale equity record (freshness) + legacy negative-qty short.
    save_position(_eq("tradestation", "MU", 100, cost_basis=10000.0, mark=11000.0,
                      as_of="2026-08-15"), store)
    save_position(_opt("tradestation", "MU", "call", 120, "2026-11-13", "short", -1,
                       cost_basis=400.0, mark=100.0), store)      # beyond 60d window

    # --- CLOSED legs -----------------------------------------------------
    save_position(_opt("robinhood", "NVDA", "call", 140, "2026-06-19", "short", 0,
                       status="closed", closed_on="2026-06-20", realized_pnl=250.0,
                       cost_basis=-500.0), store)                 # single close, no roll
    save_position(_eq("robinhood", "MSFT", 0, status="closed", closed_on="2026-07-30",
                      realized_pnl=1500.0), store)
    save_position(_opt("tradestation", "MU", "call", 110, "2026-07-10", "short", 0,
                       status="closed", closed_on="2026-07-10", realized_pnl=-150.0,
                       cost_basis=300.0), store)                  # a buyback (roll-shaped)
    save_position(_opt("robinhood", "AMD", "put", 70, "2026-07-03", "short", 0,
                       status="closed", closed_on="2026-07-05"), store)  # NO realized_pnl

    # --- snapshots -------------------------------------------------------
    for rec in (
        _snap("robinhood", "2026-07-01", 50000), _snap("robinhood", "2026-08-01", 52000),
        _snap("tradestation", "2026-07-01", 20000), _snap("tradestation", "2026-08-01", 21000),
        _snap("fidelity", "2026-07-01", 30000), _snap("fidelity", "2026-08-15", 31000),
    ):
        save_snapshot(rec, store)

    # --- scan stamp (readout only) --------------------------------------
    (store / "scan").mkdir()
    (store / "scan" / "last_scan.json").write_text(json.dumps({
        "as_of": TODAY, "ranking_basis": "12m_hv",
        "loss_triggers": {"available": True, "multiple": 1.5,
                          "fired": [{"symbol": "AMD", "broker": "robinhood",
                                     "type": "put", "strike": 80.0,
                                     "expiration": "2026-10-19", "ratio": 1.8,
                                     "fired": True}],
                          "watch": [], "unevaluable": []},
        "price_levels": {"available": True,
                         "fired": [{"symbol": "FN", "level": 457.0, "dir": "below",
                                    "set": "2026-07-15", "note": "",
                                    "first_fired": "2026-07-28", "fired_count": 5,
                                    "last_close": 440.0,
                                    "last_close_date": "2026-08-03"}],
                         "watch": [], "manual": [], "unevaluable": []},
        "dated_plans": {"available": True,
                        "overdue": [{"slug": "old-plan", "due": "2026-09-01",
                                     "days_overdue": 3, "action": "re-read thesis",
                                     "source": "dated-plans"}],
                        "due_today": [{"slug": "today-plan", "due": TODAY,
                                       "action": "check event", "source": "dated-plans"}],
                        "upcoming": [], "manual": [],
                        "counts": {"overdue": 1, "due_today": 1, "upcoming": 0,
                                   "manual": 0, "beyond_window": 0, "total": 2}},
    }))

    _fact(memory, "book-risk-params", "loss_trigger_multiple: 1.5")
    return store, memory


@pytest.fixture
def model(synthetic):
    store, memory = synthetic
    return dashboard.build_model(store, memory, today=TODAY)


# ------------------------------------------------------------- realized income

def test_three_buckets_separate_and_never_summed(model):
    r = model["realized"]
    assert r["available"] is True
    assert set(r["totals"]) == {"option_premium_realized", "assignment_equity_realized"}
    assert r["totals"]["option_premium_realized"] == pytest.approx(100.0)
    assert r["totals"]["assignment_equity_realized"] == pytest.approx(1500.0)
    # No key anywhere in the section adds the buckets into one income number.
    forbidden = {"total", "total_income", "income_total", "combined", "all_in"}
    assert not (forbidden & set(r)), "a summed income key crept in"
    assert not any("income" in k and "total" in k for k in r)
    # Interest is a THIRD bucket, unavailable-with-reason — never a number.
    assert r["interest"]["available"] is False
    assert r["interest"]["reason"]
    assert "interest" not in r["totals"]


def test_by_month_rows_keep_buckets_apart(model):
    by_month = model["realized"]["by_month"]
    assert set(by_month["2026-07"]) == {"option_premium_realized",
                                        "assignment_equity_realized"}
    assert by_month["2026-06"]["option_premium_realized"] == pytest.approx(250.0)
    assert by_month["2026-07"]["option_premium_realized"] == pytest.approx(-150.0)
    assert by_month["2026-07"]["assignment_equity_realized"] == pytest.approx(1500.0)


def test_closed_legs_missing_realized_pnl_are_visible_debt(model):
    r = model["realized"]
    assert r["closed_missing_realized_pnl"] == 1
    assert r["closed_with_realized_pnl"] == 3
    html = dashboard.render_html(model)
    assert "without realized_pnl" in html


def test_per_symbol_realized_is_totals_only(model):
    """SPEC CHANGE (review findings 2026-09-04): a rolled short leg is stored
    as a closed leg with a negative realized_pnl (the buyback) while the roll
    credit sits on a NEW record, so leg-level win/loss counts and a capture
    histogram misread every roll as a loss. The per-symbol x broker TOTAL is
    an honest sum and stays; the counts and the distribution are gone."""
    rows = {(row["symbol"], row["broker"]): row
            for row in model["realized"]["per_symbol"]}
    nvda = rows[("NVDA", "robinhood")]
    assert nvda["realized"] == pytest.approx(250.0)
    assert nvda["legs"] == 1
    assert rows[("MU", "tradestation")]["realized"] == pytest.approx(-150.0)
    assert ("AMD", "robinhood") not in rows       # no realized_pnl -> not a row
    for row in rows.values():
        assert not ({"wins", "losses", "flat"} & set(row)), "win/loss counts crept back"


def test_no_win_rate_or_capture_statistics_on_closed_legs(model):
    """SPEC CHANGE: no capture distribution / win rate over closed legs (rolls
    are not paired). Capture-so-far on OPEN short legs is unaffected."""
    r = model["realized"]
    assert "capture" not in r
    html = dashboard.render_html(model)
    assert "Capture on closed" not in html
    assert "<th>wins</th>" not in html and "<th>losses</th>" not in html
    assert "win rate" not in html.lower()
    assert "capture so far" in html                 # open-leg readout stays
    assert not hasattr(dashboard, "_CAPTURE_EDGES")  # histogram edges removed with it


# ------------------------------------------------------------------ open book

def _rows(model, broker):
    return model["open_book"]["by_broker"][broker]["rows"]


def test_loss_line_flag_uses_book_risk_params_multiple(model):
    line = model["open_book"]["loss_line"]
    assert line["available"] is True
    assert line["multiple"] == pytest.approx(1.5)
    by_key = {(r["symbol"], r["option"]["type"]): r for r in _rows(model, "robinhood")
              if r["instrument"] == "option" and r["side"] == "short"}
    amd = by_key[("AMD", "put")]
    assert amd["mark_multiple"] == pytest.approx(1.8)
    assert amd["loss_line_hit"] is True
    assert amd["capture_so_far"] == pytest.approx(-0.8)
    nvda = by_key[("NVDA", "call")]
    assert nvda["mark_multiple"] == pytest.approx(200.0 / 300.0)
    assert nvda["loss_line_hit"] is False
    html = dashboard.render_html(model)
    assert "QF-016" in html


def test_loss_line_unavailable_names_the_fact(synthetic, tmp_path):
    store, _ = synthetic
    m = dashboard.build_model(store, tmp_path / "no-memory", today=TODAY)
    line = m["open_book"]["loss_line"]
    assert line["available"] is False
    assert "book-risk-params" in line["reason"]
    rows = [r for r in _rows(m, "robinhood") if r["side"] == "short"]
    assert all(r["loss_line_hit"] is None for r in rows)
    assert "loss line: parameter unavailable (book-risk-params)" in dashboard.render_html(m)


def test_quantity_is_signed_via_datastore(model):
    mu = [r for r in _rows(model, "tradestation") if r["instrument"] == "option"][0]
    assert mu["side"] == "short"
    assert mu["signed_quantity"] == -1
    assert mu["credit"] == pytest.approx(400.0)
    assert mu["unrealized"] == pytest.approx(300.0)       # credit - mark
    eq = [r for r in _rows(model, "tradestation") if r["instrument"] == "equity"][0]
    assert eq["signed_quantity"] == 100
    assert eq["unrealized"] == pytest.approx(1000.0)      # mark - basis


def test_pmcc_pair_detected_and_adjacent(model):
    rows = _rows(model, "robinhood")
    nvda = [(i, r) for i, r in enumerate(rows) if r["symbol"] == "NVDA"]
    assert len(nvda) == 2
    (i_long, long_), (i_short, short) = sorted(nvda, key=lambda t: t[0])
    assert long_["side"] == "long" and short["side"] == "short"
    assert i_short == i_long + 1                          # adjacent, long first
    # Long expires 2027-01-15, on/after the short's 2026-09-24: a real PMCC.
    assert short["covered_by"] and "100" in short["covered_by"]
    assert "1 short covered by 1 long" in short["covered_by"]
    assert long_["covers"] and "150" in long_["covers"]
    assert "1 long covers 1 short" in long_["covers"]
    assert short["pairing_note"] is None
    assert model["open_book"]["pmcc_pairs"] == 1
    assert "1 short covered by 1 long" in dashboard.render_html(model)


def test_pmcc_short_call_not_covered_when_long_expires_first(tmp_path):
    """A long call that expires BEFORE the short is not a PMCC long: the day it
    expires the short is naked. Pairing requires long.expiration >= short's."""
    store, memory = tmp_path / "store", tmp_path / "memory"
    store.mkdir()
    save_position(_opt("robinhood", "NVDA", "call", 100, "2026-09-24", "long", 2,
                       cost_basis=3000.0, mark=3600.0), store)
    save_position(_opt("robinhood", "NVDA", "call", 150, "2027-01-15", "short", 1,
                       cost_basis=-300.0, mark=200.0), store)
    m = dashboard.build_model(store, memory, today=TODAY)
    rows = {r["side"]: r for r in _rows(m, "robinhood")}
    assert rows["short"]["covered_by"] is None
    assert rows["short"]["pairing_note"] == "no qualifying long call (expiry order)"
    assert rows["long"]["covers"] is None
    assert m["open_book"]["pmcc_pairs"] == 0
    html = dashboard.render_html(m)
    assert "no qualifying long call (expiry order)" in html
    assert "covered by" not in html


def test_open_book_totals_per_broker(model):
    rh = model["open_book"]["by_broker"]["robinhood"]
    assert rh["totals"]["mark"] == pytest.approx(3600.0 + 200.0 + 450.0)
    assert rh["totals"]["unrealized"] == pytest.approx(600.0 + 100.0 - 200.0)
    assert rh["totals"]["legs"] == 3


def test_dte_computed_from_today(model):
    by_sym = {r["symbol"]: r for r in _rows(model, "robinhood") if r["side"] == "short"}
    assert by_sym["NVDA"]["dte"] == 20
    assert by_sym["AMD"]["dte"] == 45


# ------------------------------------------------------------ expiry calendar

def test_expiry_calendar_groups_within_display_window(model):
    cal = model["expiry_calendar"]
    assert cal["available"] is True
    assert cal["window_days"] == 60
    assert "display window" in cal["window_label"]
    groups = {g["expiration"]: g for g in cal["groups"]}
    assert list(groups) == ["2026-09-24", "2026-10-19"]     # sorted, MU 11-13 excluded
    assert [l["symbol"] for l in groups["2026-09-24"]["legs"]] == ["NVDA"]
    assert cal["beyond_window"] == 2          # NVDA LEAP (2027) + MU 11-13
    assert cal["expired_still_open"] == 0


# ------------------------------------------------------------------ net worth

def test_household_as_of_is_oldest_component(model):
    nw = model["networth"]
    assert nw["available"] is True
    assert nw["household"]["as_of"] == "2026-08-01"
    assert nw["per_broker"]["fidelity"]["as_of"] == "2026-08-15"
    assert nw["per_broker"]["robinhood"]["delta"]["amount"] == pytest.approx(2000.0)
    assert nw["per_broker"]["robinhood"]["change_ex_contributions"]["available"] is False


def test_household_line_only_on_aligned_dates(model):
    nw = model["networth"]
    assert set(nw["series"]) == {"robinhood", "tradestation", "fidelity"}
    assert [pt["as_of"] for pt in nw["household_series"]] == ["2026-07-01"]
    assert nw["household_series"][0]["total_value"] == pytest.approx(100000.0)
    assert nw["household_delta"]["available"] is False
    assert nw["household_delta"]["reason"]


def test_household_line_omitted_with_reason_when_never_aligned(tmp_path):
    store = tmp_path / "store"
    store.mkdir()
    save_snapshot(_snap("robinhood", "2026-07-01", 50000), store)
    save_snapshot(_snap("fidelity", "2026-08-15", 30000), store)
    m = dashboard.build_model(store, tmp_path / "memory", today=TODAY)
    nw = m["networth"]
    assert nw["household_series"] == []
    assert nw["household_series_reason"]
    assert "household" in dashboard.render_html(m).lower()


def test_household_line_requires_pairwise_spread_within_tolerance(tmp_path):
    """Same rule as portfolio._blended_delta: every picked snapshot must lie
    within the tolerance of EVERY other, not merely of the anchor. Here each
    broker is within 5 days of the 07-05 anchor, but robinhood and fidelity
    are 9 days apart — no household point."""
    tol = dashboard.portfolio._BLEND_TOLERANCE_DAYS
    assert tol == 5                                       # fixture dates assume it
    store = tmp_path / "store"
    store.mkdir()
    save_snapshot(_snap("robinhood", "2026-07-01", 50000), store)
    save_snapshot(_snap("tradestation", "2026-07-05", 20000), store)
    save_snapshot(_snap("fidelity", "2026-07-10", 30000), store)
    m = dashboard.build_model(store, tmp_path / "memory", today=TODAY)
    nw = m["networth"]
    assert nw["household_series"] == []
    assert "of each other" in nw["household_series_reason"]
    # Pull fidelity inside the pairwise window and the point appears (the
    # datastore refuses an older as_of after a newer one, so drop it first).
    for p in (store / "snapshots").glob("fidelity__*.json"):
        p.unlink()
    save_snapshot(_snap("fidelity", "2026-07-06", 30500), store)
    m = dashboard.build_model(store, tmp_path / "memory", today=TODAY)
    pts = m["networth"]["household_series"]
    assert [p["as_of"] for p in pts] == ["2026-07-01"]
    assert pts[0]["components"] == {"robinhood": "2026-07-01", "tradestation": "2026-07-05",
                                    "fidelity": "2026-07-06"}


# ----------------------------------------------------------- header + freshness

def test_header_freshness_and_scan_stamp(model):
    h = model["header"]
    assert h["today"] == TODAY
    assert h["generated_at"]
    assert h["household_as_of"] == "2026-08-01"
    assert h["broker_as_of"]["robinhood"] == "2026-08-01"
    syms = {(w["symbol"], w["instrument"]) for w in h["freshness"]}
    assert ("MU", "equity") in syms                      # 20 days old, open
    assert ("MSFT", "equity") not in syms                # closed legs never warn
    assert h["scan"]["available"] is True
    assert h["scan"]["as_of"] == TODAY
    assert h["scan"]["ranking_basis"] == "12m_hv"


def test_header_data_age_is_oldest_input_and_freshness_is_a_count(model):
    """'generated at' is render age; 'data age' is the OLDEST input the page
    was built from (per-broker snapshot as_of, oldest open-leg as_of, scan
    as_of). The freshness list collapses to a count with a details toggle."""
    h = model["header"]
    da = h["data_age"]
    assert da["oldest_as_of"] == "2026-08-01"            # robinhood/tradestation snapshots
    assert da["source"]                                  # names which input is oldest
    assert da["age_days"] == 34
    assert da["components"]["oldest_open_leg_as_of"] == "2026-08-15"
    assert da["components"]["scan_as_of"] == TODAY
    html = dashboard.render_html(model)
    assert "data age" in html and "2026-08-01" in html
    assert "generated " in html
    assert "1 freshness warning" in html
    assert "<details>" in html and "MU equity record" in html


def test_header_lists_brokers_with_positions_but_no_snapshot(synthetic):
    store, memory = synthetic
    m = dashboard.build_model(store, memory, today=TODAY)
    assert m["header"]["brokers_without_snapshots"] == []
    assert "no snapshot series: none" in dashboard.render_html(m)
    for p in (store / "snapshots").glob("tradestation__*.json"):
        p.unlink()
    m = dashboard.build_model(store, memory, today=TODAY)
    assert m["header"]["brokers_without_snapshots"] == ["tradestation"]
    assert "no snapshot series: tradestation" in dashboard.render_html(m)


# ------------------------------------------------------------------- attention

def test_attention_is_a_readout_of_last_scan(model):
    a = model["attention"]
    assert a["available"] is True
    assert a["as_of"] == TODAY
    assert [e["symbol"] for e in a["loss_triggers"]["fired"]] == ["AMD"]
    assert [e["symbol"] for e in a["price_levels"]["fired"]] == ["FN"]
    assert [e["slug"] for e in a["dated_plans"]["overdue"]] == ["old-plan"]
    assert [e["slug"] for e in a["dated_plans"]["due_today"]] == ["today-plan"]


def test_attention_says_so_when_no_scan(synthetic):
    store, memory = synthetic
    (store / "scan" / "last_scan.json").unlink()
    m = dashboard.build_model(store, memory, today=TODAY)
    assert m["attention"]["available"] is False
    assert "last_scan.json" in m["attention"]["reason"]
    assert m["header"]["scan"]["available"] is False


# ---------------------------------------------------------- sleeve & collateral

def test_sleeve_and_collateral_percentages_with_caps_not_hardcoded(model):
    s = model["sleeve"]
    assert s["available"] is True
    assert s["snapshot_as_of"] == "2026-08-01"
    assert s["leap_marks_pct"] == pytest.approx(3600.0 / 52000.0 * 100)
    assert s["csp_collateral_pct"] == pytest.approx(8000.0 / 52000.0 * 100)
    assert "not machine-readable" in s["cap_note"]
    assert "core-leap-sleeve" in s["cap_note"] and "csp-cap-structure" in s["cap_note"]
    src = SCRIPT.read_text()
    for literal in ("0.25", "0.60", "0.40"):
        assert literal not in src, f"cap literal {literal!r} hardcoded in dashboard.py"
    assert re.search(r"(?i)(cap|sleeve|collateral)\w*\s*=\s*[\d.]+", src) is None, \
        "a cap/sleeve/collateral constant is declared in dashboard.py"


def test_sleeve_unavailable_without_robinhood_snapshot(synthetic):
    store, memory = synthetic
    for p in (store / "snapshots").glob("robinhood__*.json"):
        p.unlink()
    m = dashboard.build_model(store, memory, today=TODAY)
    assert m["sleeve"]["available"] is False
    assert "robinhood" in m["sleeve"]["reason"].lower()


# --------------------------------------------------------------------- render

SECTION_HEADINGS = ("Realized income", "Open book", "Expiry calendar", "Net worth",
                    "Attention", "Sleeve &amp; collateral")


def test_render_contains_every_section_and_nothing_external(model):
    html = dashboard.render_html(model)
    for heading in SECTION_HEADINGS:
        assert heading in html, heading
    assert "<script src=" not in html
    assert "<link" not in html
    assert "https://" not in html and "http://" not in html
    assert "@import" not in html
    assert "prefers-color-scheme" in html
    assert "<svg" in html
    assert "measuring stick, never a sizing input" in html
    assert "never synced" in html


def test_render_has_no_recommendation_language(model):
    # Presentation spec change (Ledger restyle, 2026-09-04): the guard covers
    # the page's PROSE — the stylesheet's `letter-spacing` property is not
    # language — so <style> and <script> are stripped before the check.
    html = dashboard.render_html(model)
    prose = re.sub(r"<(style|script)>.*?</\1>", "", html, flags=re.S).lower()
    assert "<style>" not in prose and "<script>" not in prose      # the strip took
    for phrase in ("you should", "run-rate", "run rate", "pacing", "on pace",
                   "recommend"):
        assert phrase not in prose, phrase


def test_render_never_stacks_the_buckets(model):
    html = dashboard.render_html(model)
    assert "grouped" in html.lower()
    assert "stacked" not in html.lower()


def test_toggles_use_a_css_class_not_the_hidden_property(model):
    """`el.hidden` does nothing on SVG <g> elements, so the broker / month
    filters toggle a CSS class on tables AND chart groups alike."""
    assert ".hidden =" not in dashboard._JS and "el.hidden" not in dashboard._JS
    assert "is-hidden" in dashboard._JS and "classList" in dashboard._JS
    assert re.search(r"\.is-hidden\s*\{[^}]*display\s*:\s*none", dashboard._CSS)
    html = dashboard.render_html(model)
    assert '<g data-broker="robinhood">' in html and '<g data-month="2026-07">' in html


# ------------------------------------------------------- write + freshness regen

def _age_page_behind(page, path):
    """Make the page OLDER than `path` (a later edit to that input file)."""
    older = os.path.getmtime(path) - 10
    os.utime(page, (older, older))


def test_write_dashboard_then_needs_regen_flips_on_store_change(synthetic):
    store, memory = synthetic
    out = dashboard.write_dashboard(store, memory, today=TODAY)
    assert Path(out) == store / "dashboard" / "index.html"
    assert Path(out).exists()
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False

    _age_page_behind(out, next((store / "positions").glob("*.json")))
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is True
    dashboard.write_dashboard(store, memory, today=TODAY)
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False
    _age_page_behind(out, store / "scan" / "last_scan.json")
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is True
    dashboard.write_dashboard(store, memory, today=TODAY)
    _age_page_behind(out, next((store / "snapshots").glob("*.json")))
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is True


def test_needs_regen_is_today_aware(synthetic):
    """DTE, 'expiration passed' and check_freshness all depend on today, so a
    page built yesterday is stale today even when no input changed. The page
    carries its own build date in a <meta> stamp; needs_regen reads it."""
    store, memory = synthetic
    out = dashboard.write_dashboard(store, memory, today=TODAY)
    assert '<meta name="dashboard-today" content="2026-09-04">' in Path(out).read_text()
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False
    assert dashboard.needs_regen(store, out, memory, today="2026-09-05") is True
    # A page with no stamp (pre-fix render) is stale by definition.
    Path(out).write_text("<!doctype html><html></html>")
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is True


def test_needs_regen_watches_the_fact_and_ignores_trades(synthetic):
    """build_model reads memory/book-risk-params.md (the loss line) and never
    reads store/trades — the watched inputs must match what is read."""
    store, memory = synthetic
    assert "trades" not in dashboard._STORE_INPUTS
    out = dashboard.write_dashboard(store, memory, today=TODAY)
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False
    _age_page_behind(out, memory / "book-risk-params.md")
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is True
    dashboard.write_dashboard(store, memory, today=TODAY)
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False
    (store / "trades").mkdir()
    trade = store / "trades" / "x.json"
    trade.write_text("{}")
    newer = os.path.getmtime(out) + 10                 # a fill stored AFTER the page
    os.utime(trade, (newer, newer))
    assert dashboard.needs_regen(store, out, memory, today=TODAY) is False


def test_needs_regen_true_when_html_missing(synthetic):
    store, memory = synthetic
    assert dashboard.needs_regen(store, store / "dashboard" / "index.html", memory,
                                 today=TODAY) is True


def test_write_dashboard_writes_model_json_sidecar(synthetic):
    store, memory = synthetic
    out = Path(dashboard.write_dashboard(store, memory, today=TODAY))
    sidecar = out.with_name("model.json")
    assert sidecar.exists()
    m = json.loads(sidecar.read_text())
    assert m["header"]["today"] == TODAY
    assert m["open_book"]["pmcc_pairs"] == 1
    assert set(m) == set(dashboard.build_model(store, memory, today=TODAY))
    assert not list(out.parent.glob("*.tmp")), "atomic write left a temp file"


def test_write_on_empty_store_degrades_every_section(tmp_path):
    store, memory = tmp_path / "store", tmp_path / "memory"
    out = dashboard.write_dashboard(store, memory, today=TODAY)
    html = Path(out).read_text()
    for heading in SECTION_HEADINGS:
        assert heading in html
    assert html.count("unavailable") >= 6
    m = dashboard.build_model(store, memory, today=TODAY)
    for key in ("realized", "open_book", "expiry_calendar", "networth",
                "attention", "sleeve"):
        assert m[key]["available"] is False, key
        assert m[key]["reason"], key


def test_pure_reader_writes_only_under_store_dashboard(synthetic):
    store, memory = synthetic
    before = {p for p in store.rglob("*") if "dashboard" not in p.parts}
    before |= set(memory.rglob("*"))
    stamps = {p: p.stat().st_mtime_ns for p in before if p.is_file()}
    dashboard.write_dashboard(store, memory, today=TODAY)
    after = {p for p in store.rglob("*") if "dashboard" not in p.parts}
    after |= set(memory.rglob("*"))
    assert after == before
    assert all(p.stat().st_mtime_ns == t for p, t in stamps.items())


# ------------------------------------------------------------------------ CLI

def _run_cli(*args):
    env = dict(os.environ, PYTHONPATH=str(SCRIPT.parent))
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, env=env)


def test_cli_if_stale_exits_zero_on_broken_store(tmp_path):
    broken = tmp_path / "store"
    broken.write_text("not a directory")
    res = _run_cli("--store", str(broken), "--memory", str(tmp_path / "m"), "--if-stale")
    assert res.returncode == 0
    assert len(res.stdout.strip().splitlines()) == 1
    assert "dashboard" in res.stdout.lower()


def test_cli_if_stale_regenerates_then_reports_fresh(synthetic):
    store, memory = synthetic
    first = _run_cli("--store", str(store), "--memory", str(memory), "--if-stale")
    assert first.returncode == 0
    assert (store / "dashboard" / "index.html").exists()
    assert len(first.stdout.strip().splitlines()) == 1
    second = _run_cli("--store", str(store), "--memory", str(memory), "--if-stale")
    assert second.returncode == 0
    assert len(second.stdout.strip().splitlines()) == 1
    assert "fresh" in second.stdout.lower() or "up to date" in second.stdout.lower()
    quiet = _run_cli("--store", str(store), "--memory", str(memory), "--if-stale", "--quiet")
    assert quiet.returncode == 0


def test_cli_if_stale_regenerates_on_day_rollover(synthetic):
    store, memory = synthetic
    _run_cli("--store", str(store), "--memory", str(memory), "--today", TODAY)
    same = _run_cli("--store", str(store), "--memory", str(memory), "--if-stale", "--today", TODAY)
    assert "fresh" in same.stdout.lower()
    next_day = _run_cli("--store", str(store), "--memory", str(memory), "--if-stale",
                        "--today", "2026-09-05")
    assert next_day.returncode == 0
    assert "regenerated" in next_day.stdout.lower()
    assert '<meta name="dashboard-today" content="2026-09-05">' in \
        (store / "dashboard" / "index.html").read_text()


def test_cli_refuses_out_outside_store_unless_allowed(synthetic, tmp_path):
    """The page holds every dollar figure the store does; it stays under the
    gitignored store/ unless the caller says otherwise explicitly."""
    store, memory = synthetic
    outside = tmp_path / "elsewhere" / "index.html"
    res = _run_cli("--store", str(store), "--memory", str(memory), "--out", str(outside))
    assert res.returncode == 0
    assert len(res.stdout.strip().splitlines()) == 1
    assert "outside" in res.stdout.lower() and "--allow-outside-store" in res.stdout
    assert not outside.exists() and not outside.parent.exists()
    assert not (store / "dashboard").exists()          # nothing written anywhere
    inside = store / "dashboard" / "custom.html"        # under the store: fine
    res = _run_cli("--store", str(store), "--memory", str(memory), "--out", str(inside))
    assert res.returncode == 0 and inside.exists()
    res = _run_cli("--store", str(store), "--memory", str(memory), "--out", str(outside),
                   "--allow-outside-store")
    assert res.returncode == 0 and outside.exists()
    assert outside.with_name("model.json").exists()


# ---------------------------------------------------------------------- hooks

HOOKS = SCRIPT.parent


def test_session_hooks_regenerate_the_page_when_stale():
    """Stop hook (session end) AND SessionStart hook (day rollover, fix 1) both
    call --if-stale, report-only, never wedging (exit status swallowed)."""
    stop = (HOOKS / "check-checkpoint.sh").read_text()
    assert "dashboard.py --if-stale" in stop
    start = (HOOKS / "check-remote.sh").read_text()
    line = [l for l in start.splitlines() if "dashboard.py --if-stale" in l]
    assert len(line) == 1
    assert "--quiet" in line[0] and line[0].rstrip().endswith("|| true")
    assert 'PY=".venv/bin/python"' in start and 'PY="python3"' in start


# ------------------------------------------- presentation: axis, legend, Ledger
# Presentation build: fix the chart axis and legend clipping, and match the
# Ledger restyle's ease of reading.
# Render-layer only; build_model is untouched by this build.

_AXIS_LABEL = re.compile(r'<text[^>]*class="axis"[^>]*>([^<]*)</text>')


def _svg_of(html, aria):
    """The one <svg> whose aria-label contains `aria`."""
    svgs = re.findall(r"<svg[^>]*>.*?</svg>", html, flags=re.S)
    hits = [s for s in svgs if aria in s]
    assert len(hits) == 1, aria
    return hits[0]


def _axis_labels(svg):
    return [t.strip() for t in _AXIS_LABEL.findall(svg)]


def test_nice_ticks_are_round_and_bracket_the_data():
    ticks = dashboard._nice_ticks(47_600.0, 52_400.0)
    assert 3 <= len(ticks) <= 7
    step = ticks[1] - ticks[0]
    assert step in (1_000.0, 2_000.0, 2_500.0, 5_000.0)
    assert ticks[0] <= 47_600.0 and ticks[-1] >= 52_400.0
    assert all(abs(t / step - round(t / step)) < 1e-9 for t in ticks)
    # A range that straddles zero keeps 0 as a tick.
    ticks = dashboard._nice_ticks(-150.0, 1_500.0)
    assert 0.0 in ticks and ticks[0] < 0
    # Degenerate range still yields a usable axis.
    assert len(dashboard._nice_ticks(5.0, 5.0)) >= 2


def test_line_chart_axis_never_negative_for_all_positive_series():
    """BUG (seen on the real page): `lo - pad` was applied unconditionally, so an
    account-value chart carried a NEGATIVE floor label. All values >= 0 must
    give a floor clamped at 0 and round tick labels."""
    series = {"a": [{"as_of": "2026-07-01", "total_value": 5_000.0},
                    {"as_of": "2026-08-01", "total_value": 6_000.0}],
              "b": [{"as_of": "2026-07-01", "total_value": 260_000.0},
                    {"as_of": "2026-08-01", "total_value": 271_000.0}]}
    svg = dashboard._svg_lines(series, [])
    labels = [l for l in _axis_labels(svg) if not re.match(r"\d{4}-\d{2}-\d{2}", l)]
    assert labels, "no y-axis labels"
    assert not any(l.startswith("-") or l.startswith("−") for l in labels), labels
    assert all(re.fullmatch(r"[\d,]+", l) for l in labels), labels     # whole, round
    assert all(int(l.replace(",", "")) % 1000 == 0 for l in labels), labels
    assert 3 <= len(labels) <= 7


def test_grouped_bars_axis_shows_zero_and_negative_floor_when_a_month_is_negative():
    """Realized months CAN be negative (a buyback). The axis must still show 0
    and a negative floor — and round labels, never a raw two-decimal max."""
    months = ["2026-06", "2026-07"]
    series = {"option_premium_realized": {"2026-06": 250.0, "2026-07": -150.0},
              "assignment_equity_realized": {"2026-06": 0.0, "2026-07": 1_486.94}}
    svg = dashboard._svg_grouped_bars(months, series)
    labels = [l for l in _axis_labels(svg) if not re.match(r"\d{4}-\d{2}", l)]
    assert "0" in labels
    assert any(l.startswith("-") for l in labels), labels
    assert "1,486.94" not in labels and not any("." in l for l in labels), labels
    assert all(re.fullmatch(r"-?[\d,]+", l) for l in labels), labels
    # All-positive months: no negative label.
    svg = dashboard._svg_grouped_bars(months, {"option_premium_realized": {"2026-06": 250.0, "2026-07": 400.0},
                                              "assignment_equity_realized": {"2026-06": 0.0, "2026-07": 1_500.0}})
    labels = [l for l in _axis_labels(svg) if not re.match(r"\d{4}-\d{2}", l)]
    assert not any(l.startswith("-") for l in labels), labels


def test_legends_are_html_lists_below_the_charts_not_svg_text(model):
    """BUG (seen on the real page): SVG legend entries sat at fixed x offsets
    (+120 / +220) and clipped ('househol'). Both legends now live in an HTML
    <ul class="legend"> under the chart, one item per series, full label."""
    html = dashboard.render_html(model)
    nw = model["networth"]
    assert nw["household_series"], "fixture should draw a household line"
    lines = _svg_of(html, "account value by broker")
    bars = _svg_of(html, "realized income by month")
    for label in ("household (aligned dates only)", "robinhood", "tradestation", "fidelity"):
        assert f">{label}</text>" not in lines, f"legend text still inside the SVG: {label}"
    for label in ("option premium (realized)", "assignment / equity (realized)"):
        assert f">{label}</text>" not in bars, f"legend text still inside the SVG: {label}"
    legends = re.findall(r'<ul class="legend">(.*?)</ul>', html, flags=re.S)
    assert len(legends) == 2
    bar_legend, line_legend = legends          # section order: realized before net worth
    assert bar_legend.count("<li") == 2
    assert "option premium (realized)" in bar_legend and "assignment / equity (realized)" in bar_legend
    assert line_legend.count("<li") == 4       # three brokers + household
    for b in ("robinhood", "tradestation", "fidelity"):
        assert f'data-broker="{b}"' in line_legend and f">{b}<" in line_legend
    assert "household (aligned dates only)" in line_legend
    assert re.search(r'class="swatch[^"]*dashed', line_legend), "household swatch must be dashed"
    # Each legend follows its chart directly.
    assert html.index(bars) < html.index('<ul class="legend">')
    assert html.index(lines) < html.rindex('<ul class="legend">')


def test_household_legend_entry_absent_when_no_household_line(tmp_path):
    store = tmp_path / "store"
    store.mkdir()
    save_snapshot(_snap("robinhood", "2026-07-01", 50000), store)
    save_snapshot(_snap("fidelity", "2026-08-15", 30000), store)
    m = dashboard.build_model(store, tmp_path / "memory", today=TODAY)
    html = dashboard.render_html(m)
    legend = re.findall(r'<ul class="legend">(.*?)</ul>', html, flags=re.S)[-1]
    assert legend.count("<li") == 2
    assert "household (aligned dates only)" not in legend


def test_svgs_scale_in_the_column_without_clipping(model):
    html = dashboard.render_html(model)
    for svg_open in re.findall(r"<svg[^>]*>", html):
        assert 'preserveAspectRatio="xMinYMin meet"' in svg_open, svg_open
        assert "viewBox=" in svg_open, svg_open
    assert re.search(r"svg\.chart\s*\{[^}]*max-width\s*:\s*100%", dashboard._CSS)
    assert re.search(r"svg\.chart\s*\{[^}]*height\s*:\s*auto", dashboard._CSS)


def test_masthead_and_title_follow_the_ledger(model):
    html = dashboard.render_html(model)
    assert "<title>The Options Ledger</title>" in html
    assert '<meta name="dashboard-today" content="2026-09-04">' in html
    assert re.search(r'<p class="eyebrow">Options book · the user.s desk</p>', html)
    assert re.search(r"<h1[^>]*>The Options Ledger</h1>", html)
    assert re.search(r'class="dateline"[^>]*>as of 2026-09-04 · generated ', html)
    assert "Where the data stands" in html
    # Every header FACT stays: broker as_of table, household, data age, freshness
    # count + details, brokers-without-snapshot line, scan stamp.
    for fact in ("broker snapshot", "dated by its OLDEST component", "data age",
                 "1 freshness warning", "<details>", "MU equity record",
                 "no snapshot series: none", "ranking_basis"):
        assert fact in html, fact


def test_summary_tiles_are_descriptive_and_never_sum_the_buckets(tmp_path):
    """Three Ledger tiles: option premium this month, household net worth,
    open short legs. Fixture puts BOTH realized buckets in the current month
    so the forbidden sum has a concrete value that must appear nowhere in the
    tile block. 14 days is a DISPLAY window and is labeled so."""
    store, memory = tmp_path / "store", tmp_path / "memory"
    store.mkdir()
    save_position(_opt("robinhood", "NVDA", "call", 140, "2026-08-21", "short", 0,
                       status="closed", closed_on="2026-09-02", realized_pnl=1_234.56,
                       cost_basis=-500.0), store)
    save_position(_eq("robinhood", "MSFT", 0, status="closed", closed_on="2026-09-03",
                      realized_pnl=2_000.0), store)
    save_position(_opt("robinhood", "AMD", "put", 70, "2026-06-19", "short", 0,
                       status="closed", closed_on="2026-06-20", realized_pnl=300.0,
                       cost_basis=250.0), store)                      # an earlier month
    save_position(_opt("robinhood", "AMD", "put", 80, "2026-09-11", "short", 1,
                       cost_basis=250.0, mark=450.0), store)          # 1.8x, 7 DTE
    save_position(_opt("robinhood", "NVDA", "call", 150, "2026-10-30", "short", 2,
                       cost_basis=-300.0, mark=200.0), store)         # 0.67x, 56 DTE
    save_position(_opt("robinhood", "NVDA", "call", 100, "2027-01-15", "long", 1,
                       cost_basis=3000.0, mark=3600.0), store)        # long: not a short leg
    save_snapshot(_snap("robinhood", "2026-08-01", 5200), store)
    save_snapshot(_snap("fidelity", "2026-08-15", 3100), store)
    _fact(memory, "book-risk-params", "loss_trigger_multiple: 1.5")
    m = dashboard.build_model(store, memory, today=TODAY)
    html = dashboard.render_html(m)
    tiles = re.search(r'<section class="tiles">(.*?)</section>', html, flags=re.S).group(1)
    assert tiles.count('class="tile"') == 3
    assert "Option premium realized — this month" in tiles
    assert "Household net worth" in tiles
    assert "Open short legs" in tiles
    assert "$1,235" in tiles                                  # whole dollars, this month
    assert "since the first record: $1,535" in tiles          # option bucket only
    assert "$8,300" in tiles and "2026-08-01" in tiles and "dated by its oldest reading" in tiles
    assert re.search(r'<div class="tile-value">2</div>', tiles)      # two short legs
    assert "1 at or past the loss line" in tiles
    assert "1 expiring within 14 days" in tiles and "display window" in tiles
    for summed in ("3,234", "3,235", "3,534", "3,535", "$3,234.56"):  # premium + assignment
        assert summed not in tiles, summed
    assert "$2,000" not in tiles                              # assignment never in the premium tile
    low = tiles.lower()
    for phrase in ("you should", "run-rate", "run rate", "pacing", "on pace", "recommend"):
        assert phrase not in low


def test_summary_tiles_degrade_with_reason_on_empty_store(tmp_path):
    m = dashboard.build_model(tmp_path / "store", tmp_path / "memory", today=TODAY)
    html = dashboard.render_html(m)
    tiles = re.search(r'<section class="tiles">(.*?)</section>', html, flags=re.S).group(1)
    assert tiles.count('class="tile"') == 3
    assert "unavailable" in tiles


def test_per_symbol_realized_renders_as_tracks_sorted_by_magnitude(model):
    """Ledger 'track' bars: width proportional to |realized| (max = 100%),
    green fill for a gain, amber for a loss, whole-dollar value at right."""
    html = dashboard.render_html(model)
    tracks = re.search(r'<div class="tracks">(.*?)</div>\s*(?:<p|<details)', html, flags=re.S).group(1)
    rows = re.findall(r'<div class="track">(.*?)</div>\s*(?=<div class="track">|$)', tracks, flags=re.S)
    assert len(rows) == 3
    syms = [re.search(r'class="track-sym">([A-Z]+)<', r).group(1) for r in rows]
    assert syms == ["MSFT", "NVDA", "MU"]                    # |1500| > |250| > |-150|
    widths = [float(re.search(r'width:\s*([\d.]+)%', r).group(1)) for r in rows]
    assert widths[0] == pytest.approx(100.0)
    assert widths[1] == pytest.approx(250 / 1500 * 100, abs=0.1)
    assert widths[2] == pytest.approx(150 / 1500 * 100, abs=0.1)
    assert 'track-fill pos' in rows[0] and 'track-fill neg' in rows[2]
    assert "$1,500" in rows[0] and "-$150" in rows[2]
    assert "robinhood" in rows[0] and "tradestation" in rows[2]   # broker small label
    # The full per-symbol table survives inside a <details>.
    assert re.search(r"<details>.*<th[^>]*>option legs</th>.*</details>", html, flags=re.S)


def test_tracks_cap_at_twelve_with_a_count_of_the_rest(tmp_path):
    store, memory = tmp_path / "store", tmp_path / "memory"
    store.mkdir()
    for i in range(15):
        save_position(_eq("robinhood", f"S{i:02d}", 0, status="closed", closed_on="2026-07-30",
                          realized_pnl=100.0 * (i + 1)), store)
    m = dashboard.build_model(store, memory, today=TODAY)
    html = dashboard.render_html(m)
    tracks = re.search(r'<div class="tracks">(.*?)</div>\s*<p', html, flags=re.S).group(1)
    assert tracks.count('<div class="track">') == 12
    assert "and 3 more" in html
    assert html.count("<td>S00</td>") == 1                    # the full table still lists it


def test_whole_dollar_formatting_for_tiles_and_tracks():
    assert dashboard._dollars(4_708.4) == "$4,708"
    assert dashboard._dollars(-150.0) == "-$150"
    assert dashboard._dollars(0) == "$0"
    assert dashboard._dollars(None) == "—"
    assert dashboard._money(4_708.4) == "4,708.40"            # tables keep two decimals


def test_ledger_palette_typography_and_dark_mode_are_self_contained(model):
    css = dashboard._CSS
    html = dashboard.render_html(model)
    # Offline: nothing external, nothing fetched.
    assert "<link" not in html and "<script src=" not in html
    assert "https://" not in html and "http://" not in html
    assert "fonts.googleapis" not in html and "@import" not in html and "url(" not in css
    # Light palette on :root; dark under prefers-color-scheme (guarded) AND [data-theme].
    assert re.search(r":root\s*\{[^}]*--ground\s*:\s*#FAF7F0", css, flags=re.I)
    assert re.search(r"--green\s*:\s*#177245", css, flags=re.I)
    assert re.search(r"--amber\s*:\s*#B07C2A", css, flags=re.I)
    assert "@media (prefers-color-scheme: dark)" in css
    assert ':root:not([data-theme="light"])' in css
    assert ':root[data-theme="dark"]' in css
    assert re.search(r'\[data-theme="dark"\]\s*\{[^}]*--ground\s*:\s*#211E19', css, flags=re.I)
    assert re.search(r"body\s*\{[^}]*background\s*:\s*var\(--ground\)", css)
    # Typography: serif display headings, sans body with real fallbacks.
    assert re.search(r"h1[^{]*\{[^}]*Georgia", css)
    assert '"Segoe UI"' in css and "system-ui" in css
    assert "tabular-nums" in css
    assert ".eyebrow" in css and "letter-spacing" in css
    assert re.search(r"main\s*\{[^}]*max-width\s*:\s*1040px", css)
    assert re.search(r"\.table-wrap\s*\{[^}]*overflow-x\s*:\s*auto", css)
    assert re.search(r"tr\.hit\s+td\s*\{[^}]*--hit-soft", css)
    assert 'class="table-wrap"' in html


def test_filters_still_toggle_the_is_hidden_class_after_restyle(model):
    html = dashboard.render_html(model)
    assert html.count('class="broker-toggle"') >= 2
    assert 'id="m-from"' in html and 'id="m-to"' in html
    assert '<tr data-month="2026-07">' in html and '<g data-month="2026-07">' in html
    assert '<div data-broker="robinhood">' in html and '<tr data-broker="robinhood">' in html
    assert "is-hidden" in dashboard._JS
