"""Lens availability is data, not narration (audit 2026-08-07, F-B6).

Doctrine under test: a scan was once logged "clean" while the csp lens
was silently down — availability was not persisted, not summarized, and had no
readout rule, and the outage became unreconstructible when the next stamp
overwrote the slot. Now: `lens_status` summarizes every block, the stamp
persists it (with `technical` and `news_lens`, the two QF-015 missed), and
fetch failures are typed separately from filter drops. All fixtures synthetic.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from screener import run_scan


def ctx(symbol, **over):
    base = {"symbol": symbol, "as_of": "2026-08-07", "spot": 100.0,
            "atm_iv": 0.40, "rv20": 0.30, "chain_liquid": True,
            "price_regime": "sideways", "iv_regime": "mid",
            "daily_closes": [{"date": f"2026-07-{d:02d}", "close": 100.0}
                             for d in range(1, 29)]}
    base.update(over)
    return base


def _plant(mem_dir, name, body):
    p = Path(str(mem_dir))
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: d\ntype: parameter\n"
        f"source: stated\ncreated: 2026-08-01\nupdated: 2026-08-01\n---\n\n{body}\n")


def test_lens_status_reports_a_down_lens_with_its_reason(tmp_path):
    _plant(tmp_path / "mem", "csp-lens-params", "prose that will not parse")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today="2026-08-07",
                 memory_dir=str(tmp_path / "mem"), news_fn=lambda *a, **k: [])
    st = r["lens_status"]
    assert st["csp_lens"]["available"] is False
    assert "csp-lens-params" in st["csp_lens"]["reason"]
    assert "csp_lens" in st["unavailable"]


def test_stamp_persists_lens_status_and_both_qf015_missing_blocks(tmp_path):
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today="2026-08-07",
                 memory_dir=str(tmp_path / "mem"), news_fn=lambda *a, **k: [])
    assert r["degraded"] is False
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert "lens_status" in stamp
    assert "technical" in stamp                    # QF-015 gap 1
    assert "news_lens" in stamp                    # QF-015 gap 2
    assert stamp["degraded"] is False
    assert stamp["fetch_failures"] == []


def test_fetch_failures_are_typed_separately_from_filter_drops(tmp_path):
    def flaky(symbol):
        if symbol == "BAD":
            raise RuntimeError("feed down")
        return ctx(symbol)
    r = run_scan(["AAPL", "GOOD", "BAD"], store_dir=str(tmp_path / "store"),
                 context_fn=flaky, today="2026-08-07",
                 memory_dir=str(tmp_path / "mem"), news_fn=lambda *a, **k: [])
    stamp = json.loads((tmp_path / "store" / "scan" / "last_scan.json").read_text())
    assert [f["symbol"] for f in stamp["fetch_failures"]] == ["BAD"]
    # still visible in excluded too — existing readers keep their shapes
    assert any(e.get("symbol") == "BAD" for e in stamp["excluded"])


def test_all_lenses_up_reads_empty_unavailable(tmp_path):
    mem = tmp_path / "mem"
    _plant(mem, "csp-lens-params",
           "own_worthy: AAPL\ncap_usd: 10000\niv_ceiling_pct: 120")
    _plant(mem, "technical-lens-params",
           "rsi_floor: 38\ngolden_cross_lens: recovery\n"
           "death_cross_lens: drawdown\ncross_lookback_sessions: 252")
    _plant(mem, "recovery-watch",
           "iv_ceiling_pct: 80\n"
           "AAPL: verdict=pass, pass_date=2026-08-01, refresh_by=2026-11-01, "
           "source=x, state=active")
    _plant(mem, "book-risk-params",
           "cluster_shortput_cap_pct: 25\ncluster_leap_cap_pct: 35\n"
           "loss_trigger_multiple: 1.5")
    _plant(mem, "price-levels",
           "AAPL: level=90; dir=below; kind=close; set=2026-08-01")
    _plant(mem, "dated-plans",
           "sleeve-review: due=2026-08-20, action=re-read sizing note, "
           "source=sleeve-note")
    _plant(mem, "spread-lens-params", "index_etfs: AAPL\nmax_loss_usd: 600")
    _plant(mem, "share-campaigns",          # B-039: the share-path readout is fact-driven too
           "AAPL: venue=rollover; verdict=pass; pass_date=2026-08-01; "
           "refresh_by=2026-11-01; source=x; held=0; target=100")
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today="2026-08-07",
                 memory_dir=str(mem), news_fn=lambda *a, **k: [],
                 # B-034: the block is UP when its fact parses; an empty chain
                 # degrades the one entry, never the lens (no network here)
                 spread_chain_fn=lambda s, t, spot: ([], False))
    assert r["lens_status"]["unavailable"] == []


def test_a_missing_fact_is_an_unavailable_lens_not_a_silent_skip(tmp_path):
    """No memory facts at all: the fact-driven lenses must read down BY NAME,
    which is exactly what that 'clean' readout lacked."""
    r = run_scan(["AAPL"], store_dir=str(tmp_path / "store"),
                 context_fn=lambda s: ctx(s), today="2026-08-07",
                 memory_dir=str(tmp_path / "mem"), news_fn=lambda *a, **k: [])
    assert set(r["lens_status"]["unavailable"]) == {
        "csp_lens", "technical", "recovery_watch", "loss_triggers",
        "price_levels", "dated_plans", "spread_lens",       # spread_lens: B-034
        "share_path"}                                       # share_path: B-039
