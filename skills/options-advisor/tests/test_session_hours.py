"""Session-hours line (B-061).

Origin: on an early-close day (the day after Thanksgiving, 1:00 PM ET) the
advisor read the book and gated trades after the close and noticed only
later; the day's trades were lost. Nothing in the readout stated the session.

`marketdata.market_status` reads Polygon's market-status endpoints (network
injected here); `screener.run_scan` stamps it as `result["session"]`;
`readout.session_line` renders it at the top of the readout and the advise
preflight. Unread never reads as open.
"""
from datetime import datetime, timezone

import readout
from marketdata import PolygonClient, market_status


UPCOMING = [
    {"exchange": "NYSE", "name": "Thanksgiving", "date": "2026-11-27", "status": "early-close",
     "open": "2026-11-27T14:30:00.000Z", "close": "2026-11-27T18:00:00.000Z"},
    {"exchange": "NASDAQ", "name": "Thanksgiving", "date": "2026-11-27", "status": "early-close",
     "open": "2026-11-27T14:30:00.000Z", "close": "2026-11-27T18:00:00.000Z"},
    {"exchange": "NYSE", "name": "Christmas", "date": "2026-12-24", "status": "early-close",
     "open": "2026-12-24T14:30:00.000Z", "close": "2026-12-24T18:00:00.000Z"},
    {"exchange": "NYSE", "name": "Christmas", "date": "2026-12-25", "status": "closed"},
    {"exchange": "NYSE", "name": "New Years Day", "date": "2027-01-01", "status": "closed"},
]


def _client(upcoming=UPCOMING, now_market="open", fail=False):
    def http_get(url):
        if fail:
            raise OSError("network down")
        if "/v1/marketstatus/upcoming" in url:
            return upcoming
        if "/v1/marketstatus/now" in url:
            return {"market": now_market, "serverTime": "2026-11-27T12:20:00-05:00"}
        raise AssertionError(url)
    return PolygonClient(api_key="test", http_get=http_get)


def _utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


# --- marketdata.market_status --------------------------------------------------

def test_market_status_reads_both_endpoints_and_keeps_nyse_only():
    st = market_status(client=_client())
    assert st["error"] is None
    assert st["market"] == "open"
    dates = [e["date"] for e in st["calendar"]]
    assert dates == ["2026-11-27", "2026-12-24", "2026-12-25", "2027-01-01"]
    assert st["calendar"][0]["close"] == "2026-11-27T18:00:00.000Z"


def test_market_status_failure_is_reported_not_raised():
    st = market_status(client=_client(fail=True))
    assert st["market"] is None and st["calendar"] is None
    assert "network down" in st["error"]


# --- readout.session_line -------------------------------------------------------

def test_early_close_before_the_close_says_half_day_and_minutes_left():
    st = market_status(client=_client())
    line = readout.session_line(st, now=_utc("2026-11-27T17:05:00"))  # 09:05 PST
    assert "Half-day" in line and "10:00 AM PST" in line and "55 min left" in line


def test_early_close_after_the_close_says_closed_and_next_session():
    st = market_status(client=_client())
    line = readout.session_line(st, now=_utc("2026-11-27T18:05:00"))  # 10:05 PST
    assert "closed" in line.lower() and "10:00 AM PST" in line
    assert "Mon Nov 30" in line


def test_regular_day_names_the_close_and_the_next_early_close():
    st = market_status(client=_client())
    line = readout.session_line(st, now=_utc("2026-12-21T16:00:00"))  # Mon 08:00 PST
    assert "1:00 PM PST" in line
    assert "Thu Dec 24" in line and "early close" in line.lower()


def test_holiday_reads_closed_today():
    st = market_status(client=_client())
    line = readout.session_line(st, now=_utc("2026-12-25T17:00:00"))
    assert "closed today" in line.lower() and "Christmas" in line


def test_weekend_reads_closed():
    st = market_status(client=_client())
    line = readout.session_line(st, now=_utc("2026-11-28T17:00:00"))  # Saturday
    assert "closed" in line.lower() and "Mon Nov 30" in line


def test_unread_session_never_reads_open():
    for st in (None, {}, market_status(client=_client(fail=True))):
        line = readout.session_line(st, now=_utc("2026-11-27T17:05:00"))
        assert "not read" in line and "open" not in line.lower().replace("not read", "")


def test_render_scan_leads_with_the_session_line():
    st = market_status(client=_client())
    text = readout.render_scan({"as_of": "2026-11-27", "session": st}, today="2026-11-27",
                               now=_utc("2026-11-27T17:05:00"))
    before = text[:text.index("## Needs a decision today")]
    lines = [l for l in before.splitlines() if l.strip() and not l.startswith("> **Warning")]
    assert lines and "Half-day" in lines[0]


def test_render_scan_without_a_session_says_not_read():
    text = readout.render_scan({"as_of": "2026-11-27"}, today="2026-11-27",
                               now=_utc("2026-11-27T17:05:00"))
    before = text[:text.index("## Needs a decision today")]
    assert "Market session:** not read" in before


def test_preflight_carries_the_session_line(tmp_path):
    st = market_status(client=_client())
    pre = readout.advise_preflight(str(tmp_path), str(tmp_path), scan={"as_of": "2026-11-27", "session": st},
                                   today="2026-11-27", now=_utc("2026-11-27T18:05:00"))
    assert "Market closed** for the day at 10:00 AM PST (early close)" in pre["text"]
