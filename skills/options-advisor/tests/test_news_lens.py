"""News lens (G-029 / FW-7.14) — unusual-news readout over HELD names.

Doctrine under test: READOUT ONLY — "risk posture and context, never
directional timing" (RESEARCH §4i); it never feeds gates, sizing, or ranking
(byte-identity test); held names only, derived from open positions (equity AND
option underliers); a deterministic unusual-filter keeps routine coverage
(price recaps, analyst PT changes, listicles) OUT; articles dedupe by id
across tickers; one bad fetch degrades one name, never the lens or the scan;
a missing API key reports unavailable WITH the reason; zero hits stay an
available-but-empty block (FW-7.13 "silence is the design"); every output
string passes the banned-words test (no entry language, mirroring the
recovery-watch pattern). All HTTP is mocked — nothing here touches the
network.
"""
import json
import re as _re

import pytest

import screener
from marketdata import PolygonClient
from screener import news_lens, run_scan


# --- fixtures ----------------------------------------------------------------

def ctx(symbol, atm_iv=0.40, rv=0.30, liquid=True, regime="sideways", **over):
    base = {
        "symbol": symbol,
        "as_of": "2026-08-03",
        "spot": 100.0,
        "price_regime": regime,
        "iv_regime": "high",
        "chain_liquid": liquid,
        "atm_iv": atm_iv,
        "realized_vol": rv,
        # Required since FRAMEWORK v2.11: `ranked` orders on IV minus 12-month RV
        # (FW-7.2); without it the name is excluded, and the tests below assert
        # the scan still ranks AAA while the news lens degrades.
        "realized_vol_12m": rv,
        "return_20d": 0.02,
        "source": "polygon",
    }
    base.update(over)
    return base


def pos(symbol, instrument="equity", qty=100, **over):
    r = {"symbol": symbol, "instrument": instrument, "quantity": qty,
         "broker": "fidelity", "as_of": "2026-08-02"}
    r.update(over)
    return r


def art(aid, title, tickers, description="", keywords=(), insights=(),
        published="2026-08-02T12:00:00Z", publisher="Newswire Daily",
        url=None):
    return {
        "id": aid,
        "title": title,
        "description": description,
        "tickers": list(tickers),
        "keywords": list(keywords),
        "insights": list(insights),
        "published_utc": published,
        "publisher": {"name": publisher},
        "article_url": url or f"https://example.com/{aid}",
    }


def neg(ticker):
    return {"ticker": ticker, "sentiment": "negative",
            "sentiment_reasoning": "event coverage"}


def feed(articles_by_symbol):
    """news_fn stub: records calls, returns canned articles per symbol."""
    calls = []

    def news_fn(ticker, published_gte, limit):
        calls.append({"ticker": ticker, "gte": published_gte, "limit": limit})
        return articles_by_symbol.get(ticker, [])

    news_fn.calls = calls
    return news_fn


TODAY = "2026-08-03"


def lens(positions, articles_by_symbol, since="2026-08-01"):
    fn = feed(articles_by_symbol)
    block = news_lens(positions, fn, TODAY, since)
    block["_calls"] = fn.calls
    return block


# --- the Polygon client capability ------------------------------------------

def test_news_client_hits_reference_news_with_ticker_and_window():
    seen = {}

    def fake_get(url):
        seen["url"] = url
        return {"results": [{"id": "a1"}]}

    client = PolygonClient("SECRETKEY", http_get=fake_get)
    out = client.news("cohr", published_gte="2026-08-01", limit=50)
    assert out == [{"id": "a1"}]
    assert "/v2/reference/news" in seen["url"]
    assert "ticker=COHR" in seen["url"]
    assert "published_utc.gte=2026-08-01" in seen["url"]
    assert "limit=50" in seen["url"]
    assert "apiKey=SECRETKEY" in seen["url"]
    # omitted window never reaches the request
    client.news("COHR")
    assert "published_utc.gte" not in seen["url"]


# --- the unusual filter (deterministic; labeled operational convention) ------

def test_unusual_filter_matches_the_event_classes():
    articles = {
        "AAA": [art("m1", "Acme agrees to merger with AAA in $9B deal", ["AAA"]),
                art("m2", "Activist investor discloses 13D in AAA", ["AAA"])],
        "BBB": [art("u1", "Fund faces margin call, unwinds BBB holding", ["BBB"])],
        "CCC": [art("r1", "DOJ opens antitrust probe into CCC", ["CCC"])],
        "DDD": [art("g1", "DDD cuts full-year guidance on weak demand", ["DDD"])],
    }
    block = lens([pos(s) for s in ("AAA", "BBB", "CCC", "DDD")], articles)
    surfaced = {e["article_url"] for e in block["entries"]}
    assert len(block["entries"]) == 5
    assert {"https://example.com/" + a for a in ("m1", "m2", "u1", "r1", "g1")} == surfaced
    # every entry carries the required fields
    for e in block["entries"]:
        assert e["tickers"]
        assert e["published"]
        assert e["publisher"] == "Newswire Daily"
        assert e["article_url"].startswith("https://")
        assert e["description"]
        assert "unconfirmed" in e


def test_unusual_filter_matches_commercial_partnership_class():
    # QF-061: a network-technology partnership deal touched
    # held names and matched no class; these are the real headline shapes.
    articles = {
        "QQQ": [art("c1", "SpaceX signs deal with Qualcomm to provide network technology for U.S. mobile service", ["QQQ"]),
                art("c2", "SpaceX selects Qualcomm to accelerate Starlink Mobile's nationwide 5G network", ["QQQ"]),
                art("c3", "Qualcomm, SpaceX Partner to Power Starlink Mobile's U.S. 5G Network", ["QQQ"]),
                art("c4", "Qualcomm Wins Biggest 5G Deal with SpaceX for Starlink Mobile", ["QQQ"]),
                art("c5", "SpaceX Taps Qualcomm to Build Nationwide Starlink Mobile Network", ["QQQ"]),
                # routine shapes that must NOT match
                art("n1", "QQQ deals with a chip shortage as demand cools", ["QQQ"]),
                art("n2", "Why QQQ stock is a great deal right now", ["QQQ"]),
                art("n3", "QQQ to report earnings next week", ["QQQ"])],
    }
    block = lens([pos("QQQ")], articles)
    surfaced = {e["article_url"].rsplit("/", 1)[1] for e in block["entries"]}
    assert surfaced == {"c1", "c2", "c3", "c4", "c5"}
    assert all(e["matched_class"] == "commercial partnership / supply deal"
               for e in block["entries"])


def test_strategic_investment_class_matches_dollar_stakes_not_listicles():
    # QF-063: a multi-billion strategic placement surfaced under the wrong class.
    articles = {
        "AAA": [art("i1", "Stock Market Today: AAA Rises on Plan to Invest $2.5 Billion in Anthropic", ["AAA"]),
                art("i2", "AAA takes a $500 million stake in a robotics startup", ["AAA"]),
                art("i3", "AAA joins the $26 billion private placement", ["AAA"]),
                art("x1", "If I Were in My 20s, I'd Invest in This AI ETF and Hold It Forever", ["AAA"]),
                art("x2", "3 reasons AAA is a great investment right now", ["AAA"])],
    }
    block = lens([pos("AAA")], articles)
    surfaced = {e["article_url"].rsplit("/", 1)[1]: e["matched_class"] for e in block["entries"]}
    assert set(surfaced) == {"i1", "i2", "i3"}
    assert surfaced["i1"] == "strategic investment / private placement"
    assert surfaced["i3"] == "strategic investment / private placement"
    # "takes a stake" is already the M&A / stake-building class (checked first) - either label is right
    assert surfaced["i2"] in {"M&A / stake-building", "strategic investment / private placement"}


def test_product_launch_class_only_on_issuer_wires():
    # QF-063: an issuer's general-availability release matched nothing.
    wire = dict(publisher="GlobeNewswire Inc.")
    articles = {
        "BBB": [art("p1", "BBB Showcases 6th Gen Processors to Lead Next Era of AI Computing", ["BBB"],
                    description="BBB today announced general availability of its 6th Gen processors.", **wire),
                art("p2", "BBB launches new accelerator platform for data centers", ["BBB"], **wire),
                # same words from a non-issuer publisher must stay out
                art("p3", "BBB launches new accelerator platform for data centers", ["BBB"]),
                art("p4", "Why BBB stock popped today", ["BBB"], **wire)],
    }
    block = lens([pos("BBB")], articles)
    surfaced = {e["article_url"].rsplit("/", 1)[1] for e in block["entries"]}
    assert surfaced == {"p1", "p2"}
    assert all(e["matched_class"] == "product launch (issuer wire)" for e in block["entries"])


def test_routine_coverage_stays_out():
    articles = {
        "AAA": [
            art("p1", "AAA shares slip 2% as chip sector wobbles",
                ["AAA"], description="Shares of AAA fell on a broad tech pullback."),
            art("p2", "Analyst raises price target on AAA to $95",
                ["AAA"], keywords=["price target", "analyst rating"]),
            art("p3", "3 semiconductor stocks to watch this week", ["AAA"],
                keywords=["listicle", "stocks to watch"]),
        ],
    }
    block = lens([pos("AAA")], articles)
    assert block["entries"] == []
    assert block["breadth"]["articles_seen"] == 3


def test_negative_sentiment_plus_discrete_event_keywords_passes_through():
    discrete = art("s1", "AAA hit by cybersecurity incident", ["AAA"],
                   keywords=["cybersecurity", "data breach"],
                   insights=[neg("AAA")])
    routine_neg = art("s2", "AAA slides after mixed week", ["AAA"],
                      keywords=["markets", "weekly recap"],
                      insights=[neg("AAA")])
    wrong_name = art("s3", "ZZZ hit by product recall", ["AAA", "ZZZ"],
                     keywords=["recall"], insights=[neg("ZZZ")])
    positive = art("s4", "AAA resolves plant outage", ["AAA"],
                   keywords=["outage"],
                   insights=[{"ticker": "AAA", "sentiment": "positive"}])
    block = lens([pos("AAA")], {"AAA": [discrete, routine_neg, wrong_name, positive]})
    assert [e["article_url"] for e in block["entries"]] == ["https://example.com/s1"]


# --- dedupe across tickers ---------------------------------------------------

def test_article_deduped_across_tickers_and_carries_both_names():
    shared = art("x1", "Conglomo to acquire AAA, BBB divisions", ["AAA", "BBB"])
    block = lens([pos("AAA"), pos("BBB")],
                 {"AAA": [shared], "BBB": [shared]})
    (e,) = block["entries"]
    assert e["tickers"] == ["AAA", "BBB"]


# --- held-name derivation ----------------------------------------------------

def test_held_names_cover_equity_and_option_underliers_open_only():
    positions = [
        pos("AAA", qty=100),                       # equity
        pos("BBB", "option", 1,
            option={"side": "long", "type": "call",
                    "strike": 150.0, "expiration": "2028-01-21"}),
        pos("CCC", "option", -2,
            option={"side": "short", "type": "put",
                    "strike": 90.0, "expiration": "2026-09-18"}),
        pos("DDD", qty=0),                         # closed — no exposure
        pos("EEE", qty=50),                        # sub-round-lot is still exposure
    ]
    block = lens(positions, {})
    assert {c["ticker"] for c in block["_calls"]} == {"AAA", "BBB", "CCC", "EEE"}
    assert block["breadth"]["held_names"] == 4


# --- per-name isolation and unavailability -----------------------------------

def test_one_bad_fetch_degrades_that_name_never_the_lens():
    good = art("m1", "Acme agrees to merger with BBB", ["BBB"])

    def news_fn(ticker, published_gte, limit):
        if ticker == "AAA":
            raise RuntimeError("Polygon request failed (HTTP 500)")
        return [good]

    block = news_lens([pos("AAA"), pos("BBB")], news_fn, TODAY, "2026-08-01")
    (fail,) = block["fetch_failures"]
    assert fail["symbol"] == "AAA"
    assert "HTTP 500" in fail["reason"]
    assert [e["article_url"] for e in block["entries"]] == ["https://example.com/m1"]


def test_run_scan_news_lens_unavailable_with_reason_on_missing_key(tmp_path, monkeypatch):
    import datastore
    import marketdata
    datastore.save_position(pos("AAA", qty=200), str(tmp_path))

    class NoKeyClient:
        def __init__(self, *a, **k):
            raise RuntimeError("POLYGON_API_KEY not set (env or .env)")

    monkeypatch.setattr(marketdata, "PolygonClient", NoKeyClient)
    out = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                   memory_dir=str(tmp_path / "mem"), today=TODAY)
    nl = out["news_lens"]
    assert nl["available"] is False
    assert "POLYGON_API_KEY" in nl["reason"]
    assert [e["symbol"] for e in out["ranked"]] == ["AAA"]  # the scan still ran


# --- silence contract --------------------------------------------------------

def test_zero_hits_is_available_empty_and_silent_by_design():
    block = lens([pos("AAA")], {"AAA": [
        art("p1", "AAA shares tick up in quiet session", ["AAA"])]})
    assert block["entries"] == []
    assert block["fetch_failures"] == []
    assert "silence is the design" in block["notes"]


# --- cap ---------------------------------------------------------------------

def test_cap_keeps_newest_drops_oldest_and_reports_the_count():
    articles = [art(f"m{i:02d}", f"Suitor number {i} makes tender offer for AAA",
                    ["AAA"], published=f"2026-08-01T{i:02d}:00:00Z")
                for i in range(12)]
    block = lens([pos("AAA")], {"AAA": articles})
    assert len(block["entries"]) == 10
    assert block["breadth"]["dropped_oldest"] == 2
    kept = [e["article_url"] for e in block["entries"]]
    # newest first; the two OLDEST (m00, m01) are the ones dropped
    assert kept[0] == "https://example.com/m11"
    assert "https://example.com/m00" not in kept
    assert "https://example.com/m01" not in kept


# --- single-source labeling --------------------------------------------------

def test_single_source_story_is_labeled_unconfirmed():
    solo = art("m1", "Acme agrees to merger with AAA", ["AAA"])
    block = lens([pos("AAA")], {"AAA": [solo]})
    (e,) = block["entries"]
    assert e["unconfirmed"] is True


def test_corroborated_story_is_not_labeled_unconfirmed():
    a1 = art("m1", "Acme agrees to merger with AAA", ["AAA"],
             publisher="Newswire Daily")
    a2 = art("m2", "AAA confirms merger talks with Acme", ["AAA"],
             publisher="Business Journal")
    block = lens([pos("AAA")], {"AAA": [a1, a2]})
    assert len(block["entries"]) == 2
    assert all(e["unconfirmed"] is False for e in block["entries"])


# --- banned words (mirrors the recovery-watch pattern) -----------------------

def test_news_lens_output_never_uses_entry_language():
    scenarios = [
        lens([pos("AAA")], {"AAA": [
            art("m1", "Acme agrees to merger with AAA", ["AAA"]),
            art("r1", "FTC opens investigation into AAA", ["AAA"])]}),
        lens([pos("AAA")], {"AAA": []}),
    ]

    def failing(ticker, published_gte, limit):
        raise RuntimeError("HTTP 429")

    scenarios.append(news_lens([pos("AAA")], failing, TODAY, "2026-08-01"))
    for block in scenarios:
        block.pop("_calls", None)
        text = json.dumps(block)
        for banned in (r"\bbuy\b", r"\benter\b", r"\bgreen ?light\b",
                       r"\bgo long\b", r"\badd\b"):
            assert not _re.search(banned, text, _re.IGNORECASE), \
                f"banned entry language {banned!r} in news lens output"


# --- the §4i framing ---------------------------------------------------------

def test_notes_carry_the_4i_framing_verbatim_and_no_gate_role():
    block = lens([pos("AAA")], {})
    assert "risk posture and context, never directional timing" in block["notes"]
    for word in ("gates", "sizing", "ranking"):
        assert word in block["notes"]


# --- run_scan wiring ---------------------------------------------------------

def test_run_scan_attaches_news_lens_with_injected_feed(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=200), str(tmp_path))
    fn = feed({"AAA": [art("m1", "Acme agrees to merger with AAA", ["AAA"])]})
    out = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                   memory_dir=str(tmp_path / "mem"), today=TODAY, news_fn=fn)
    nl = out["news_lens"]
    assert nl["available"] is True
    (e,) = nl["entries"]
    assert e["tickers"] == ["AAA"]


def test_run_scan_news_window_starts_at_the_last_scan_stamp(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=200), str(tmp_path))
    scan_dir = tmp_path / "scan"
    scan_dir.mkdir()
    (scan_dir / "last_scan.json").write_text(json.dumps({"as_of": "2026-07-31"}))
    fn = feed({})
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             memory_dir=str(tmp_path / "mem"), today=TODAY, news_fn=fn)
    assert fn.calls[0]["gte"] == "2026-07-31"


def test_run_scan_news_window_falls_back_two_days_without_a_stamp(tmp_path):
    import datastore
    datastore.save_position(pos("AAA", qty=200), str(tmp_path))
    fn = feed({})
    run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
             memory_dir=str(tmp_path / "mem"), today=TODAY, news_fn=fn)
    assert fn.calls[0]["gte"] == "2026-08-01"           # 2026-08-03 minus 2 days


def test_run_scan_with_no_held_names_reports_empty_without_a_client(tmp_path):
    # Empty store: no held names, so the default client is never constructed
    # and no fetch happens — the block is available and empty.
    out = run_scan(["AAA"], store_dir=str(tmp_path), context_fn=lambda s: ctx(s),
                   memory_dir=str(tmp_path / "mem"), today=TODAY)
    nl = out["news_lens"]
    assert nl["available"] is True
    assert nl["entries"] == []
    assert nl["breadth"]["held_names"] == 0


# --- news never feeds gates, sizing, or ranking (byte-identity) --------------

def test_ranked_csp_and_overwrite_are_byte_identical_with_and_without_news(tmp_path):
    import datastore
    from usermemory import write_fact
    hits = {"AAA": [art("m1", "Acme agrees to merger with AAA", ["AAA"]),
                    art("r1", "DOJ opens antitrust probe into AAA", ["AAA"])]}
    outs = {}
    for label, articles in (("with", hits), ("without", {})):
        store = tmp_path / label / "store"
        mem = tmp_path / label / "mem"
        datastore.save_position(pos("AAA", qty=200), str(store))
        write_fact(str(mem), "csp-lens-params", "CSP lens parameters",
                   "own_worthy: AAA\ncap_usd: 45000\niv_ceiling_pct: 120")
        outs[label] = run_scan(["AAA"], store_dir=str(store),
                               context_fn=lambda s: ctx(s), today=TODAY,
                               memory_dir=str(mem), news_fn=feed(articles))
    assert len(outs["with"]["news_lens"]["entries"]) == 2
    assert outs["without"]["news_lens"]["entries"] == []
    for key in ("ranked", "csp_lens", "overwrite_lens", "leap_lens", "excluded"):
        assert (json.dumps(outs["with"][key], sort_keys=True, default=str)
                == json.dumps(outs["without"][key], sort_keys=True, default=str)), \
            f"{key} changed when news hits appeared — news must never feed it"
