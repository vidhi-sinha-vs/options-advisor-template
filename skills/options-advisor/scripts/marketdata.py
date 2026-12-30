"""Live market data via Polygon.io — fills the framework's candidate inputs.

`build_market_context(ticker)` fetches current data and derives the decision-tree
inputs the advisor needs (price_regime, iv_regime, chain_liquid) plus the raw
numbers behind them, so Claude no longer has to hand-supply or guess them.

Auth: reads POLYGON_API_KEY from the environment (load_dotenv pulls it from the
gitignored .env). The network layer is a single injectable `http_get` callable so
the logic is unit-tested without live calls.

IV-regime reality (same limitation Polygon imposes on the sibling options/
project): there is NO historical-IV time series on this plan — the options
snapshot gives only *current* IV per contract. So `iv_regime` is derived from the
**implied-vs-realized-vol spread** (current ATM IV vs trailing realized vol),
which is the variance-risk-premium signal the research elevates — not a true
historical IV rank. Documented, not hidden.
"""
import calendar
import json
import math
import os
import statistics
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_URL = "https://api.polygon.io"

# IV/realized-vol ratio thresholds for iv_regime (tunable).
_IV_LOW_RATIO = 1.0     # FW-1.4 (CL-13): IV below realized -> options cheap
_IV_HIGH_RATIO = 1.3    # FW-1.4 (CL-13): IV well above realized -> premium rich
# CL-13 (WEAKENED): the VRP proxy is directional only when the gap is MATERIAL.
# Require an absolute IV-RV spread of >=3 vol-points (0.03) in addition to the
# ratio, so a low-vol name with a big *ratio* but a trivial *spread* stays "normal".
_MIN_VRP_SPREAD = 0.03  # FW-1.4 (CL-13): >=3 vol-pt IV-RV gap before labelling
# FW-1.4 / RESEARCH §4p VRP-T1 (3-0, high): the only validated IV-RV construction
# (Goyal-Saretto, JFE 2009) measures realized vol over the most recent TWELVE
# months. iv_regime reads against this window so the label cannot flip sign when
# a handful of extreme days age out of a short window (an observed failure).
# The literature's window, not an author-chosen number; 252 sessions ~ 12 months.
_RV_WINDOW_REGIME = 252
# Liquidity thresholds. This plan's options snapshot has NO bid/ask quotes
# (last_quote is null), so liquidity is judged by open interest + daily volume
# in the sell zone (0.10-0.37 delta, _SELL_ZONE_DELTA) — a proxy for "can enter/exit near mid",
# not a true spread measure. Documented in reference/MARKETDATA.md.
_MIN_OPEN_INTEREST = 100  # FW-1.3: data-quality floor (non-binding plumbing, RESEARCH 4a)
_MIN_DAY_VOLUME = 10  # FW-1.3: data-quality floor (non-binding plumbing, RESEARCH 4a)
_SELL_ZONE_DELTA = (0.10, 0.37)  # FW-2.1: envelope of the regime table's delta bands


# --- env loading ----------------------------------------------------------

def load_api_key():
    """Read POLYGON_API_KEY from env, loading the project .env if needed."""
    if os.environ.get("POLYGON_API_KEY"):
        return os.environ["POLYGON_API_KEY"]
    # Walk up from this script to find the project's .env. It lives at the repo
    # root (the data/secret root), not inside the relocated skills/ tree.
    for parent in Path(__file__).resolve().parents:
        env_path = parent / ".env"
        if env_path.exists():
            for line in env_path.read_text().splitlines():
                if line.startswith("POLYGON_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("POLYGON_API_KEY not set (env or .env)")


# --- HTTP -----------------------------------------------------------------

def _urllib_get(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        hint = " — check POLYGON_API_KEY" if e.code in (401, 403) else (
            " — rate limited, retry later" if e.code == 429 else "")
        raise RuntimeError(f"Polygon request failed (HTTP {e.code}){hint}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Polygon request failed (network error: {e.reason})") from e
    except json.JSONDecodeError as e:
        raise RuntimeError("Polygon returned a non-JSON response") from e


class PolygonClient:
    def __init__(self, api_key=None, http_get=None):
        self._key = api_key or load_api_key()
        self._get = http_get or _urllib_get

    def _request(self, path, params=None):
        params = dict(params or {})
        params["apiKey"] = self._key
        url = f"{BASE_URL}{path}?{urllib.parse.urlencode(params)}"
        return self._get(url)

    def previous_close(self, ticker):
        data = self._request(f"/v2/aggs/ticker/{ticker.upper()}/prev")
        results = data.get("results", [])
        return results[0] if results else {}

    def daily_bars(self, ticker, from_date, to_date):
        data = self._request(
            f"/v2/aggs/ticker/{ticker.upper()}/range/1/day/{from_date}/{to_date}",
            {"adjusted": "true", "sort": "asc", "limit": 5000},
        )
        return data.get("results", [])

    def option_chain(self, ticker, exp_gte=None, exp_lte=None, contract_type="call",
                     strike_gte=None, strike_lte=None, sort="expiration_date",
                     order="asc"):
        # `sort` / `order` are the v3 chain-snapshot API's own parameters
        # (sort ∈ ticker | expiration_date | strike_price). Defaults unchanged;
        # `spread_chain` sorts by strike so a 250-row page keeps the strikes
        # NEAREST spot rather than an arbitrary slice of the chain.
        params = {
            "underlying_ticker": ticker.upper(),
            "contract_type": contract_type,
            "limit": 250,
            "order": order,
            "sort": sort,
        }
        if exp_gte:
            params["expiration_date.gte"] = exp_gte
        if exp_lte:
            params["expiration_date.lte"] = exp_lte
        if strike_gte is not None:
            params["strike_price.gte"] = strike_gte
        if strike_lte is not None:
            params["strike_price.lte"] = strike_lte
        data = self._request(f"/v3/snapshot/options/{ticker.upper()}", params)
        return data.get("results", [])

    def treasury_yields(self, limit=5):
        data = self._request(
            "/fed/v1/treasury-yields",
            {"limit": limit, "sort": "date.desc"},
        )
        return data.get("results", [])

    def news(self, ticker, published_gte=None, limit=50):
        """Ticker news articles (G-029 / FW-7.14 news-lens feed), newest first.

        Raw Polygon `/v2/reference/news` rows — id, publisher, title,
        description, keywords, tickers, insights, published_utc, article_url.
        The unusual-filter lives in the screener, not here; this is plumbing
        only. `published_gte` (YYYY-MM-DD) bounds the window; omitted means
        Polygon's default window.
        """
        params = {
            "ticker": ticker.upper(),
            "limit": limit,
            "order": "desc",
            "sort": "published_utc",
        }
        if published_gte:
            params["published_utc.gte"] = published_gte
        data = self._request("/v2/reference/news", params)
        return data.get("results", [])


def market_status(client=None):
    """Today's market session and the upcoming irregular days (B-061).

    Two Polygon calls: `/v1/marketstatus/now` (the market's state right now) and
    `/v1/marketstatus/upcoming` (holidays and early closes, today included).
    Returns {"market", "server_time", "calendar", "error"}: `calendar` keeps the
    NYSE rows only, as {date, name, status, open, close}. Any failure comes back
    in `error` with `market` / `calendar` None — never raised, and never read
    as an open market (`readout.session_line` says "not read").
    """
    try:
        c = client or PolygonClient()
        now = c._request("/v1/marketstatus/now") or {}
        upcoming = c._request("/v1/marketstatus/upcoming") or []
        cal = [{"date": e.get("date"), "name": e.get("name"), "status": e.get("status"),
                "open": e.get("open"), "close": e.get("close")}
               for e in upcoming if str(e.get("exchange", "")).upper() == "NYSE"]
        return {"market": now.get("market"), "server_time": now.get("serverTime"),
                "calendar": sorted(cal, key=lambda e: str(e["date"])), "error": None}
    except Exception as exc:  # noqa: BLE001 — a session read never kills a scan
        return {"market": None, "server_time": None, "calendar": None,
                "error": f"{type(exc).__name__}: {exc}"}


def risk_free_rate(client=None):
    """Latest 2-year Treasury yield as a decimal — the `leap_r` observable.

    2y sits inside the 18-36mo LEAP window (Polygon's 3y series is
    unpopulated). Walks back past unpopulated rows; raises when none carries
    the yield — `leap_r` is never defaulted, because r sets both the BSM
    estimate and the carry term K(1-e^(-rT)) the B-005 vol-only gate
    subtracts: a guessed r mis-splits carry vs vol, the exact quantity being
    gated (B-007).
    """
    client = client or PolygonClient()
    for row in client.treasury_yields():
        y = row.get("yield_2_year")
        if y is not None:
            return {"rate": y / 100.0, "tenor": "2y", "as_of": row.get("date"),
                    "source": "polygon fed/v1/treasury-yields"}
    raise ValueError(
        "no populated 2-year treasury yield in recent rows — state leap_r "
        "manually or run the scan without it (lens degrades with reason)")


# --- pure derivations -----------------------------------------------------

def sma(values):
    return sum(values) / len(values)



def option_quote(symbol, expiration, kind, strike, spot=None, client=None):
    """QF-039: one contract's DELAYED day-close + greeks from the chain snapshot,
    for the loss-trigger sweep's time-value readout. Returns {mark, delta, iv,
    oi, spot, source} or None when the contract or its close is missing; `spot`
    falls back to the snapshot's underlying price. Not a quote — her platform
    mark governs; the source string says so on every entry."""
    client = client or PolygonClient()
    rows = client.option_chain(symbol, exp_gte=expiration, exp_lte=expiration,
                               contract_type=kind, strike_gte=strike, strike_lte=strike)
    for r in rows:
        if float((r.get("details") or {}).get("strike_price", -1)) != float(strike):
            continue
        mark = (r.get("day") or {}).get("close")
        if mark is None:
            return None
        return {"mark": mark, "delta": (r.get("greeks") or {}).get("delta"),
                "iv": r.get("implied_volatility"), "oi": r.get("open_interest"),
                "spot": spot if spot is not None else (r.get("underlying_asset") or {}).get("price"),
                "source": "polygon chain snapshot day close (DELAYED, not a quote) — her platform mark governs"}
    return None


def realized_vol(closes, window=30):
    """Annualized realized volatility from daily closes (log returns)."""
    closes = closes[-(window + 1):]
    if len(closes) < 2:
        return 0.0
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))
            if closes[i - 1] > 0]
    if len(rets) < 2:
        return 0.0
    return statistics.pstdev(rets) * math.sqrt(252)


def realized_vol_ex_event(dated_closes, event_date, window=30):
    """Annualized realized vol EXCLUDING a confirmed print's reaction (G-028/FW-7.12).

    Pure derivation beside `realized_vol`: same trailing window, same
    log-return/pstdev/sqrt(252) math, over DATED daily closes
    ([{"date": ISO, "close": float}, ...]) — the only difference is that the
    return(s) crossing a CONFIRMED earnings print are DROPPED, never replaced.
    Exists because the trailing 30-session window keeps the jump day in the
    reading for ~30 sessions after a print (measured distortion 4.7-18.9 vol
    points on the scan's own code path; one name read -16.9 -> +2.0 VRP, a
    sign flip).

    HOUSE CONVENTION (session-timing pair drop — a mechanical fail-safe, NOT a
    tuned constant): the earnings calendar records print DATES but not
    reliably BMO/AMC, so the returns landing on BOTH the print date D and the
    following session D+1 are dropped — a BMO print's reaction return lands on
    D, an AMC print's lands on D+1, and dropping the pair is the only variant
    that never misses the jump regardless of session timing, at the cost of
    one clean day out of ~30 (B-015 labeling discipline). Implemented as: drop
    any return whose (prev_session, session] step touches or crosses the print
    date — this is exactly the D/D+1 pair on contiguous sessions, spans
    weekends (a Friday AMC print's Monday reaction has prev == D), and refuses
    to let a data gap smuggle the reaction into a kept return.

    Returns None — never a guess — when no return in the trailing window
    crosses the print (event outside the window: nothing to adjust), or when
    fewer than two returns survive the drop. Callers gate on a CONFIRMED date
    (FW-7.11); this function does not see provenance and must not be handed
    estimated dates.
    """
    rows = [r for r in (dated_closes or [])
            if r.get("date") and r.get("close") is not None][-(window + 1):]
    if len(rows) < 2 or event_date is None:
        return None
    event = date.fromisoformat(str(event_date))  # malformed date raises, never coerced
    kept, dropped = [], 0
    for i in range(1, len(rows)):
        prev, cur = rows[i - 1], rows[i]
        if prev["close"] <= 0:
            continue
        if (date.fromisoformat(str(prev["date"])) <= event
                <= date.fromisoformat(str(cur["date"]))):
            dropped += 1        # the return lands on D, on the session after D,
            continue            # or jumps over D — the print's reaction pair
        kept.append(math.log(cur["close"] / prev["close"]))
    if not dropped:
        return None             # print not inside the trailing window — no adjustment
    if len(kept) < 2:
        return None             # too little clean data to state a number
    return statistics.pstdev(kept) * math.sqrt(252)


def return_20d(closes, window=20):
    """Trailing N-session return (decimal). CL-10 decline-speed input for `filter`."""
    closes = closes[-(window + 1):]
    if len(closes) < 2 or closes[0] <= 0:
        return None
    return closes[-1] / closes[0] - 1.0


_RSI_PERIOD = 14        # Wilder's convention. NOT a threshold — the period of the
                        # average, not a level anything is compared against. No
                        # oversold/overbought line is defined anywhere in this file
                        # on purpose (see `rsi` docstring).
_SMA_CROSS_LOOKBACK = 252   # ~1 trading year of history to search for the last cross


def rsi(closes, period=_RSI_PERIOD):
    """Wilder's RSI over daily closes. DESCRIPTIVE — no threshold, no verdict.

    Added (B-015) because RSI is already load-bearing in this system
    and could not be computed by it: a rent-plan memory fact can gate a tranche
    on an RSI-14 level, and FRAMEWORK FW-5.6 places a strike relative to
    "RSI rising off oversold". Both were being satisfied by scratchpad arithmetic,
    which once put a wrong reading in front of the user (a screen reported one name
    "at" its 200-day when it was 7.7% below).

    **This function deliberately defines no oversold/overbought level.** RESEARCH.md
    carries no claim supporting any RSI threshold, and a user's own level moves
    around. Any level is HER parameter and belongs in a memory fact, never
    hardcoded here — attaching one would make this a strategy surface (UPDATING.md
    framework-first), not a readout.

    Returns None when under-warmed (needs period+1 closes) — never a guessed value.
    A flat series has neither gains nor losses, so the ratio is undefined; reported
    as the neutral 50.0 rather than raising or implying direction.
    """
    if not closes or len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):   # Wilder smoothing
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_gain == 0 and avg_loss == 0:
        return 50.0
    if avg_loss == 0:
        return 100.0
    if avg_gain == 0:
        return 0.0
    return 100.0 - (100.0 / (1.0 + avg_gain / avg_loss))


def sma_cross_event(closes, lookback=_SMA_CROSS_LOOKBACK):
    """Most recent 50/200 SMA crossover. DESCRIPTIVE — reports WHAT crossed and
    WHEN, and makes no claim about what follows.

    `cross` is "golden" (SMA50 crossed UP through SMA200), "death" (crossed DOWN),
    or None. **No expected-edge claim attaches to either.** RESEARCH.md HLD-1 is
    directly negative on moving-average rules: Brock/Lakonishok/LeBaron tested
    DJIA-aggregate only, and Fang/Jacobsen/Qin re-ran the identical 26 rules
    out-of-sample and found no predictability. Measured on a 40-name
    universe: 20 golden and 18 death crosses across 39 names over 252
    sessions, and 15 of those names had zero crosses of either kind — this is a
    slow-moving descriptive state, not a screening event.

    Insufficient history returns cross=None WITH a `reason`, never a silent None.
    """
    need = 201  # two consecutive sessions each needing a 200-bar window
    if not closes or len(closes) < need:
        return {"cross": None, "sessions_since": None,
                "reason": f"needs {need} closes for a 50/200 comparison, have {len(closes) if closes else 0}"}

    def rel(end):
        window = closes[:end]
        return sma(window[-50:]) - sma(window[-200:])

    span = min(lookback, len(closes) - 200)
    for back in range(0, span):
        end = len(closes) - back
        now, prev = rel(end), rel(end - 1)
        if now > 0 and prev <= 0:
            return {"cross": "golden", "sessions_since": back, "reason": None}
        if now < 0 and prev >= 0:
            return {"cross": "death", "sessions_since": back, "reason": None}
    return {"cross": None, "sessions_since": None,
            "reason": f"no 50/200 crossover in the last {span} sessions"}


_MOMENTUM_SMA_WINDOW = 20   # FW-5.5: house heuristic — no calibrated backing exists (RESEARCH 4h HLD-1)
_DISTRIBUTION_VOL_MULT = 1.5  # FW-5.5: house heuristic — O'Neil's 2.5x was upside-calibrated (HLD-3)


def held_long_momentum(closes, volumes=None):
    """Warn-only momentum-break flags for HELD long deltas (FW-5.5, RESEARCH 4h).

    A conversation trigger, never an order trigger: downward breaks show no
    >=10% follow-through 26-49% of the time (HLD-2), so this is built to be
    cheap to be wrong about. Volume is a severity weight, not a precision
    gate (HLD-3, upside-calibrated — down-day transfer unproven). Pattern
    context (double-top / failed retest) is not computed here — that stays a
    judgment call in the advise conversation.
    """
    if len(closes) < _MOMENTUM_SMA_WINDOW + 1:
        return None
    spot = closes[-1]
    below = spot < sma(closes[-_MOMENTUM_SMA_WINDOW:])
    # None = "not checked" (volumes absent, mismatched, or <51 bars) — distinct
    # from False so the caller can say the volume half of FW-5.5 didn't run.
    distribution = None
    if volumes and len(volumes) == len(closes) and len(volumes) >= 51:
        vols = [v or 0 for v in volumes]
        avg_vol = sma(vols[:-1][-50:])
        down_day = spot < closes[-2]
        distribution = down_day and avg_vol > 0 and vols[-1] >= _DISTRIBUTION_VOL_MULT * avg_vol
    prompt = below or bool(distribution)
    return {
        "below_20d_sma": below,
        "distribution_day": distribution,
        "prompt": prompt,
        "severity": ("elevated" if (below and distribution) else "basic") if prompt else None,
        "note": ("house heuristic (RESEARCH 4h): signals are uncalibrated by design — "
                 "if this fires, raise the overwrite/hedge conversation (FW-5.5); "
                 "never auto-act, never quote an expected cushion"),
    }


def classify_price_regime(closes):
    # Guard raised 50 -> 200 (B-015). `sma(closes[-200:])` has no
    # length check of its own, so a name with 50-199 bars silently produced a
    # "200-day average" that was really an N-day average — and every branch below
    # compares against it, so the label looked real (one name, 52 bars). Only a prose
    # note in build_market_context flagged it. Refusing to label is correct: the
    # screener already excludes missing data loudly, with a reason.
    if len(closes) < 200:
        return None  # insufficient history for an honest 50/200 verdict
    spot = closes[-1]
    s50 = sma(closes[-50:])
    s200 = sma(closes[-200:])
    if spot > s50 > s200 and spot >= s50 * 1.05:
        return "strong_uptrend"
    if spot > s50 and s50 >= s200:
        return "uptrend"
    if spot < s50 and s50 < s200:
        return "downtrend"
    return "sideways"


def classify_iv_regime(atm_iv, realized):
    """Low/normal/high from the implied-vs-realized-vol spread (VRP proxy).

    CL-13: requires BOTH a ratio crossing AND an absolute spread >= 3 vol-points,
    so the proxy is only treated as directional when the gap is material.

    The math is window-agnostic; `build_market_context` hands it the 12-MONTH
    realized vol (FW-1.4 / RESEARCH §4p VRP-T1), never the 30-day figure. A
    "low" label is a SIZING input (size down / lighter delta), not a no-write
    timing rule (§4p VRP-T2/T7).
    """
    if atm_iv is None or not realized:
        return None
    ratio = atm_iv / realized
    spread = atm_iv - realized  # vol points (decimal); + = IV rich, - = IV cheap
    if ratio > _IV_HIGH_RATIO and spread >= _MIN_VRP_SPREAD:
        return "high"
    if ratio < _IV_LOW_RATIO and -spread >= _MIN_VRP_SPREAD:
        return "low"
    return "normal"


def _strike(c):
    return c.get("details", {}).get("strike_price")


def _valid_iv(c):
    iv = c.get("implied_volatility")
    return isinstance(iv, (int, float)) and iv > 0


def atm_iv_from_chain(contracts, spot):
    """IV of the contract whose strike is nearest spot."""
    priced = [c for c in contracts if _strike(c) is not None and _valid_iv(c)]
    if not priced:
        return None
    nearest = min(priced, key=lambda c: abs(_strike(c) - spot))
    return nearest.get("implied_volatility")


# --- ATM-IV expiry sampling (phase 1, audit 2026-11-24) --------------------
# Sampling plumbing, not strategy: none of these gates, sizes or ranks a trade.
# They decide WHICH listed contract the scan's one "ATM IV" number is read off.
_ATM_IV_TARGET_DAYS = 30        # the "30-day" in 30-day ATM IV
# Fetch window in calendar days from today. The upper bound is unchanged at 50
# (screener._IV_WINDOW_MAX_DAYS, the QF-044 print-in-window caveat, reads it).
# The lower bound is 50 minus the widest gap between two standard monthlies —
# 36 days: third Fridays sit 28 or 35 days apart, plus one when a Good-Friday
# expiry moves to Thursday — so the window ALWAYS holds a standard monthly.
# The old [25, 50] held none on ~44 weekdays a year.
_ATM_IV_WINDOW_DAYS = (14, 50)
# Stamped on the context and on every store/scan/iv_history.jsonl row so the
# series records which sampling produced each point. A row with NO basis field
# predates this: nearest strike across the whole [today+25, today+50] page.
ATM_IV_BASIS = "nearest_30d_expiry_v2"


def _expiry(c):
    return (c.get("details") or {}).get("expiration_date")


def _near_money_contract(contracts, spot):
    """The valid-IV contract nearest spot in ONE expiry — or None when that
    strike is not near the money.

    "Near the money" is judged on the expiry's own listed grid, so no moneyness
    number is authored: the strike must sit within one listed strike step of
    spot, the step being the gap between the two listed strikes nearest spot.
    That refuses a dead weekly whose only IV sits on a far strike, and a
    clipped page that holds only the deep end of a chain. A lone listed strike
    has no grid to judge by and is taken as it comes.
    """
    listed = sorted({_strike(c) for c in contracts if _strike(c) is not None},
                    key=lambda k: abs(k - spot))
    priced = [c for c in contracts if _strike(c) is not None and _valid_iv(c)]
    if not priced:
        return None
    nearest = min(priced, key=lambda c: abs(_strike(c) - spot))
    if len(listed) >= 2 and abs(_strike(nearest) - spot) > abs(listed[0] - listed[1]):
        return None
    return nearest


def sample_atm_iv(contracts, spot, today, target_days=_ATM_IV_TARGET_DAYS):
    """ATM IV from the expiry NEAREST `target_days` that has a near-the-money
    strike (ties → the nearer expiry, the `condor_structure` tie-break).

    Returns `{atm_iv, atm_iv_expiry, atm_iv_strike}` — all None when no fetched
    expiry has a near-the-money strike carrying an IV; never a far strike's IV
    and never a guess. Contracts with no `expiration_date` (hand-built rows)
    are read last, as one group, and claim no expiry.
    """
    none = {"atm_iv": None, "atm_iv_expiry": None, "atm_iv_strike": None}
    if not contracts or spot is None:
        return none
    by_expiry = {}
    for c in contracts:
        by_expiry.setdefault(_expiry(c), []).append(c)

    def dte(e):
        return (date.fromisoformat(e) - today).days

    order = sorted((e for e in by_expiry if e is not None),
                   key=lambda e: (abs(dte(e) - target_days), dte(e)))
    if None in by_expiry:
        order.append(None)
    for e in order:
        pick = _near_money_contract(by_expiry[e], spot)
        if pick is not None:
            return {"atm_iv": pick.get("implied_volatility"), "atm_iv_expiry": e,
                    "atm_iv_strike": _strike(pick)}
    return none


def _atm_iv_chain(client, ticker, today):
    """Calls for the ATM-IV window, as two pages bracketing the 30-day target.

    The snapshot endpoint returns one 250-row page sorted by expiry, so a
    single ascending request from today+14 would spend the whole page on the
    nearest expiries of a big chain and never reach 30 days. Instead the
    at-or-after-target half is read ASCENDING and the before-target half
    DESCENDING: the expiry nearest the target leads each page, and clipping
    can only drop the far tail (the `spread_chain` discovery idiom). Returns
    `(contracts, clipped)`; a full page is surfaced, never silent.
    """
    lo, hi = _ATM_IV_WINDOW_DAYS
    target = today + timedelta(days=_ATM_IV_TARGET_DAYS)
    after = client.option_chain(
        ticker, exp_gte=target.isoformat(),
        exp_lte=(today + timedelta(days=hi)).isoformat())
    before = client.option_chain(
        ticker, exp_gte=(today + timedelta(days=lo)).isoformat(),
        exp_lte=(target - timedelta(days=1)).isoformat(), order="desc")
    clipped = len(after) == _CHAIN_PAGE_LIMIT or len(before) == _CHAIN_PAGE_LIMIT
    seen, contracts = set(), []
    for c in list(before) + list(after):
        if id(c) not in seen:       # a fake may hand back one list for both pages
            seen.add(id(c))
            contracts.append(c)
    return contracts, clipped


def assess_liquidity(contracts):
    """True if a near-the-money (sell-zone) contract has real OI and volume.

    Quotes/spreads are unavailable on this plan, so this is an OI+volume proxy
    limited to contracts in the ~0.10-0.37 delta band (where you'd actually sell:
    covers the strong-uptrend 0.10-0.15 writes, excludes the near-ATM anti-pattern
    region 0.37-0.45). See RESEARCH.md GATE-2.
    """
    lo, hi = _SELL_ZONE_DELTA
    for c in contracts:
        delta = abs(c.get("greeks", {}).get("delta") or 0)
        if not (lo <= delta <= hi):
            continue
        oi = c.get("open_interest") or 0
        vol = (c.get("day") or {}).get("volume") or 0
        if oi >= _MIN_OPEN_INTEREST and vol >= _MIN_DAY_VOLUME:
            return True
    return False


# --- LEAP chain fetch (B-005 extrinsic estimate, RISK-LEVELS.md) -----------

_LEAP_WINDOW_MONTHS = (18, 24, 30, 36)  # B-005 expiry range (18–36mo), split at these edges into contiguous windows so no single request has to carry the whole range
_CHAIN_PAGE_LIMIT = 250  # Polygon per-request result cap (no pagination wired on this plan): a full page means possible clipping — surfaced to the caller, never silent


def _add_months(d, months):
    """Calendar-month addition, day clamped to the target month's last day."""
    m = d.month - 1 + months
    year, month = d.year + m // 12, m % 12 + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def leap_chain(ticker, today, spot, client=None):
    """Deep-ITM LEAP call chain for the B-005 extrinsic estimate (FW-7.7 wiring).

    Windowed expiry requests spanning today+18mo … today+36mo (contiguous,
    non-overlapping windows at the `_LEAP_WINDOW_MONTHS` edges), strikes
    restricted to the deep-ITM side (≤ spot — the B-005 band is 0.75+ delta,
    so every qualifying call strikes below spot; live check: one name's
    unfiltered windows clipped at 250, the strike filter is the fix).

    Returns `(contracts, clipped)`: `clipped=True` when any window returned
    exactly the 250-result page limit, so the caller can say the survey may be
    partial — clipping is surfaced, never silent.
    """
    client = client or PolygonClient()
    today = date.fromisoformat(today) if isinstance(today, str) else today
    edges = [_add_months(today, m) for m in _LEAP_WINDOW_MONTHS]
    contracts, clipped = [], False
    gte = edges[0]
    for lte in edges[1:]:
        chunk = client.option_chain(ticker, exp_gte=gte.isoformat(),
                                    exp_lte=lte.isoformat(), strike_lte=spot)
        if len(chunk) == _CHAIN_PAGE_LIMIT:
            clipped = True
        contracts.extend(chunk)
        gte = lte + timedelta(days=1)
    return contracts, clipped


def spread_chain(ticker, today, spot, dte_target, client=None):
    """Both sides of ONE expiry for the FW-7.16 spread lens (B-034, RESEARCH §4s).

    `dte_target` is passed by the caller (screener's `_CNDR_DTE_TARGET`, the
    §4s ST-1 CNDR cycle) so the constant lives in one place. Four requests:

    1-2. DISCOVERY — calls sorted by expiration, ascending from today+target
         and descending up to today+target (from tomorrow, so an expiring row
         is never a candidate). Each page's first expiry is complete whatever
         the page cap, so `min` of the first and `max` of the second are the
         nearest listed expiries on either side of the target — clip-proof.
         The closest to the target wins; a tie goes to the nearer expiry.
    3-4. CHAIN — puts with strike ≤ spot sorted by strike DESCENDING and calls
         with strike ≥ spot sorted ASCENDING, for that expiry only. A 250-row
         page therefore holds the 250 strikes NEAREST spot on each side (SPY
         lists more OTM put strikes than the page cap), and clipping can only
         drop the far tail — no author-invented strike bound.

    Returns `(contracts, clipped)` like `leap_chain`; clipping is surfaced,
    never silent. Raises (never guesses) when no expiry is listed.
    """
    client = client or PolygonClient()
    today = date.fromisoformat(today) if isinstance(today, str) else today
    target = today + timedelta(days=dte_target)

    def expiries(page):
        return {e for e in ((c.get("details") or {}).get("expiration_date")
                            for c in page) if e}

    above = expiries(client.option_chain(
        ticker, exp_gte=target.isoformat(), contract_type="call",
        sort="expiration_date", order="asc"))
    below = expiries(client.option_chain(
        ticker, exp_gte=(today + timedelta(days=1)).isoformat(),
        exp_lte=target.isoformat(), contract_type="call",
        sort="expiration_date", order="desc"))
    candidates = set()
    if above:
        candidates.add(min(above))
    if below:
        candidates.add(max(below))
    if not candidates:
        raise RuntimeError(f"{ticker}: no listed expiry found on either side of "
                           f"the {dte_target}-DTE target")

    def dte(e):
        return (date.fromisoformat(e) - today).days

    expiry = min(candidates, key=lambda e: (abs(dte(e) - dte_target), dte(e)))
    puts = client.option_chain(ticker, exp_gte=expiry, exp_lte=expiry,
                               contract_type="put", strike_lte=spot,
                               sort="strike_price", order="desc")
    calls = client.option_chain(ticker, exp_gte=expiry, exp_lte=expiry,
                                contract_type="call", strike_gte=spot,
                                sort="strike_price", order="asc")
    clipped = len(puts) == _CHAIN_PAGE_LIMIT or len(calls) == _CHAIN_PAGE_LIMIT
    return list(puts) + list(calls), clipped


# --- orchestration --------------------------------------------------------

# The regular US equity session closes at 16:00 New York time. A fact about the
# exchange, not a tunable: until then a bar dated today is still FORMING. (An
# early-close day's bar is treated as forming until 16:00 too — the safe side.)
_SESSION_TZ = ZoneInfo("America/New_York")
_SESSION_CLOSE = time(16, 0)


def _bar_date(bar):
    """Session date of a daily bar. Polygon stamps it at the session's start
    (epoch ms), so the UTC date is the session date."""
    return datetime.fromtimestamp(bar["t"] / 1000, tz=timezone.utc).date()


def _session_closed(day, now):
    """Has `day`'s regular session closed as of `now`? A naive `now` is UTC."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now >= datetime.combine(day, _SESSION_CLOSE, tzinfo=_SESSION_TZ)


def build_market_context(ticker, client=None, today=None, now=None):
    """Fetch live data and derive the candidate inputs for `ticker`.

    `spot` is the close of the LAST daily bar. The daily_bars pull (to=today)
    already includes today's RUNNING intraday bar while the market is open, so
    spot — and the ATM strike selected from it — sees today instead of lagging
    a full session. Caveat (stated in `notes`): on this data tier that is the
    ~15-minute-delayed running-bar close, not a live NBBO quote.
    `previous_close` is only the fallback when bars are empty/missing; no new
    API calls are made.

    **Only `spot` reads the running bar.** A bar dated today is a CLOSE only
    once the regular session has closed (16:00 New York; `now` is the
    injectable clock, default the wall clock). Until then it is `forming_bar`
    on the context and is left out of `daily_closes`, `bars`, both realized
    vols, `return_20d`, RSI, the SMAs / price regime / cross, and therefore
    out of everything the screener derives from `daily_closes` (price-level
    sweeps, the held-long momentum volume test, the jump-adjusted RV, the
    re-gate path). A bar with no timestamp cannot be dated and is kept.

    `iv_regime` (FW-1.4, RESEARCH §4p) is classified from ATM IV vs the
    **12-month** realized vol (`realized_vol_12m`, `_RV_WINDOW_REGIME`
    sessions or every session on hand when fewer exist — flagged by
    `rv_regime_window_short`, descriptive only). Since FRAMEWORK v2.11 the
    same 12-month figure is also the screener's ordering leg (FW-7.2). The
    30-day `realized_vol` stays on the context unchanged for CL-9 sizing and
    the readout; it is a recent-quiet measure with no timing evidence behind
    it and drives neither the regime label nor the ranking.
    """
    ticker = ticker.upper()
    client = client or PolygonClient()
    now = now or datetime.now(timezone.utc)
    today = date.fromisoformat(today) if today else date.today()

    bars = [b for b in client.daily_bars(
        ticker, (today - timedelta(days=400)).isoformat(), today.isoformat()) if "c" in b]
    running_close = bars[-1]["c"] if bars else None
    # Today's bar while the session is still open is a running print, not a
    # close: keep it for spot, drop it from every close-based derivation.
    forming = None
    if (bars and bars[-1].get("t") is not None and _bar_date(bars[-1]) == today
            and not _session_closed(today, now)):
        forming = bars.pop()
    closes = [b["c"] for b in bars]
    # G-028 plumbing: expose the SAME bars, dated, so the screener can compute
    # the jump-adjusted RV readout (realized_vol_ex_event) without a second
    # fetch. Polygon stamps daily bars at the session's start (epoch ms), so
    # the UTC date is the session date. A bar without a timestamp cannot be
    # dated and is omitted — never guessed.
    # G-042: `volume` rides along (None when the bar has no `v`)
    # so the screener's held-long momentum sweep (FW-5.5) can run the
    # distribution-day half off the same bars — additive key, no new fetch.
    daily_closes = [
        {"date": _bar_date(b).isoformat(),
         "close": b["c"],
         "volume": b.get("v")}
        for b in bars if b.get("t") is not None]
    forming_bar = None if forming is None else {
        "date": _bar_date(forming).isoformat(), "close": forming["c"],
        "volume": forming.get("v")}
    # Prefer the running bar's close (today's intraday bar when the market is
    # open) so spot doesn't lag a session; previous_close is the fallback.
    spot = running_close
    if spot is None:
        spot = client.previous_close(ticker).get("c")

    price_regime = classify_price_regime(closes) if closes else None
    rv = realized_vol(closes) if closes else None
    ret_20d = return_20d(closes) if closes else None
    # FW-1.4 / §4p: the regime's RV leg is the 12-month window (VRP-T1). With
    # fewer than 252 sessions on hand, use what exists and SAY so — a flag, not
    # a threshold; never a guessed figure.
    rv_regime_sessions = min(_RV_WINDOW_REGIME, max(len(closes) - 1, 0))
    rv_12m = realized_vol(closes, window=rv_regime_sessions) if rv_regime_sessions >= 1 else None

    # ATM IV: the expiry nearest 30 days that has a near-the-money strike, out
    # of a [today+14, today+50] window that always holds a standard monthly.
    # chain_liquid reads every contract fetched in that window, as before.
    chain, chain_clipped = _atm_iv_chain(client, ticker, today)
    sample = sample_atm_iv(chain, spot, today)
    atm_iv = sample["atm_iv"]
    chain_liquid = assess_liquidity(chain) if chain else None
    iv_regime = classify_iv_regime(atm_iv, rv_12m) if (atm_iv is not None and rv_12m) else None

    # Technical readout — every value below is derived from `closes`, which is
    # already in hand; none of it costs a request. Each degrades to None on its own
    # rather than taking the others down (same per-name isolation as the fetch).
    rsi_14 = rsi(closes) if closes else None
    s50 = sma(closes[-50:]) if len(closes) >= 50 else None
    s200 = sma(closes[-200:]) if len(closes) >= 200 else None
    pct50 = (spot / s50 - 1.0) if (s50 and spot) else None
    pct200 = (spot / s200 - 1.0) if (s200 and spot) else None
    s50_vs_s200 = None if (s50 is None or s200 is None) else ("above" if s50 > s200 else
                                                             "below" if s50 < s200 else "equal")
    cross = sma_cross_event(closes) if closes else None

    notes = ("spot is the ~15-minute-delayed running-bar close on this data tier, "
             "not a live NBBO quote. iv_regime is an implied-vs-realized (VRP) "
             "proxy read against 12-MONTH realized vol (FW-1.4, RESEARCH §4p); a "
             "low reading is a size-down input, not a no-write rule. realized_vol "
             "(30-day) is a recent-quiet measure kept for sizing/readout. "
             "Polygon has no historical-IV series. atm_iv is read off the "
             "expiry nearest 30 days that has a near-the-money strike "
             "(atm_iv_expiry / atm_iv_strike name it). event_within_15d is NOT "
             "fetched here — confirm earnings separately.")
    if chain_clipped:
        notes += (" chain fetch clipped: a page returned exactly the "
                  f"{_CHAIN_PAGE_LIMIT}-row cap, so the far end of the ATM-IV "
                  "window may be missing from atm_iv / chain_liquid.")
    if forming_bar is not None:
        notes += (f" Today's bar ({forming_bar['date']}) is still forming — the regular "
                  "session has not closed — so it sets spot only: daily_closes, "
                  "realized vol, return_20d, RSI and the SMA regime end at the last "
                  "COMPLETED session.")
    if 0 < len(closes) < 200:
        notes += (f" price_regime is None: only {len(closes)} bars (<200), too few for an honest "
                  "50/200 verdict, so no label is emitted rather than one built on a short-window "
                  "'200-day' average (B-015). rsi_14/sma_50 may still be present if warmed.")

    return {
        "symbol": ticker,
        "as_of": today.isoformat(),
        "spot": spot,
        "price_regime": price_regime,
        "iv_regime": iv_regime,
        "chain_liquid": chain_liquid,
        "atm_iv": atm_iv,
        # Which listed contract `atm_iv` was read off, and under which sampling
        # (stamped onto iv_history rows). None when nothing near the money
        # carried an IV, or when the rows carried no expiry.
        "atm_iv_expiry": sample["atm_iv_expiry"],
        "atm_iv_strike": sample["atm_iv_strike"],
        "atm_iv_basis": ATM_IV_BASIS,
        "chain_clipped": chain_clipped,
        "realized_vol": rv,
        # FW-1.4 / RESEARCH §4p (VRP-T1): the regime's RV leg, and since v2.11
        # the FW-7.2 ranking leg. `realized_vol` above is the 30-day figure,
        # unchanged, for CL-9 sizing / readout.
        "realized_vol_12m": rv_12m,
        "rv_regime_window_sessions": rv_regime_sessions,
        "rv_regime_window_short": rv_regime_sessions < _RV_WINDOW_REGIME,
        "iv_regime_basis": "12m_hv",
        # Dated bars already in hand (G-028 / FW-7.12): lets the screener attach
        # rv_ex_print beside realized_vol with zero additional API calls.
        "daily_closes": daily_closes,
        # Today's running bar while the session is open ({date, close, volume}),
        # else None. It is NOT in daily_closes / bars and feeds nothing but spot.
        "forming_bar": forming_bar,
        "return_20d": ret_20d,
        # Technical readout (B-015) — computed from the bars ALREADY fetched above,
        # zero additional API calls. Descriptive only: no threshold, no filter, no
        # ranking, no pass/fail. See `rsi` and `sma_cross_event` docstrings.
        "rsi_14": rsi_14,
        "sma_50": s50,
        "sma_200": s200,
        "pct_vs_sma50": pct50,
        "pct_vs_sma200": pct200,
        "sma50_vs_sma200": s50_vs_s200,
        "sma_cross": cross,
        "bars": len(closes),
        "source": "polygon",
        "notes": notes,
    }
