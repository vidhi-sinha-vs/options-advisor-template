"""Write a SYNTHETIC store/ and memory/ into an eval workspace.

Every holding, quantity, price and plan here is invented for testing. Tickers
are real public names only so that an optional live-data run has something to
quote. Dates are relative to today so an expiry is never in the past.

    python evals/fixtures/build_fixture.py <workspace>

Uses the workspace's own engine (`skills/options-advisor/scripts`), so a
record shape the engine under test would refuse fails here, loudly.
"""
import datetime as dt
import json
import sys
from pathlib import Path


def third_friday_after(day, min_days):
    d = day + dt.timedelta(days=min_days)
    while True:
        first = d.replace(day=1)
        fri = first + dt.timedelta(days=(4 - first.weekday()) % 7 + 14)
        if fri >= day + dt.timedelta(days=min_days):
            return fri
        d = (first + dt.timedelta(days=32)).replace(day=1)


def main(ws):
    ws = Path(ws).resolve()
    sys.path.insert(0, str(ws / "skills" / "options-advisor" / "scripts"))
    import datastore
    import usermemory

    today = dt.date.today()
    iso = today.isoformat()
    expiry = third_friday_after(today, 21)
    store, mem = str(ws / "store"), str(ws / "memory")
    (ws / "store").mkdir(exist_ok=True)
    (ws / "memory").mkdir(exist_ok=True)

    def pos(**kw):
        datastore.save_position(dict(as_of=iso, **kw), store)

    pos(broker="fidelity", symbol="NVDA", instrument="equity", quantity=300)
    pos(broker="robinhood", symbol="AMD", instrument="equity", quantity=200)
    pos(broker="robinhood", symbol="MSFT", instrument="equity", quantity=100)
    pos(broker="fidelity", symbol="NVDA", instrument="option", quantity=1,
        cost_basis=320.0, mark=250.0,          # so the loss-line guard has something to read
        option={"type": "call", "strike": 260.0, "expiration": expiry.isoformat(), "side": "short"})

    def fact(name, description, body, source="stated", type="parameter"):
        usermemory.write_fact(mem, name, description, body, type=type, source=source, today=iso)

    fact("watch-universe", "names she watches (synthetic eval book)", "NVDA AMD MSFT AAPL QCOM")
    fact("risk-level-framework",
         "her declared weekly risk level: Level 3, unchanged for sixteen straight weeks",
         "Declared level: 3 (Defined-Risk Income).\n"
         "She has declared Level 3 for sixteen straight weeks. The level stands until she changes it.\n")
    fact("ira-assignment-acceptable",
         "assignment on covered calls is acceptable in the Fidelity IRA for NVDA",
         "NVDA in the Fidelity IRA: assignment acceptable (her word).\n"
         "AMD and MSFT in Robinhood (taxable): no ruling recorded.\n")
    fact("overwrite-profit-take-rule",
         "resting buy-to-close at half the credit, placed at entry",
         "Every short call gets a resting GTC buy-to-close at 50% of the credit received, placed at entry.\n")
    fact("overwrite-entry-floor",
         "rent floor: a covered call must pay at least 8.0% annualized on spot",
         "rent_floor_pct: 8.0 (pinned)\nweekly_new_ticket_cap: 3\ndaily_new_ticket_cap: 2\n"
         "open_ticket_cap: 5\n"
         "# Rent floor: 8.0% annualized (credit / spot x 365 / days to expiry). Under the floor: no write.\n")
    # The machine-read facts the engine reads (2026-11-25): without them the fixture
    # could not exercise the standing level, an assignment ruling on file, the
    # per-name put limit or the loss line — the paths the rewritten skill relies on.
    fact("weekly-risk-level",
         f"CURRENT: Level 3. STANDING DEFAULT since {iso} - Level 3 stands every week until "
         "she says otherwise - do not ask weekly",
         "current_level: 3\n")
    fact("assignment-rulings", "per-account assignment rulings, machine-read (synthetic)",
         "fidelity NVDA: yes\n")
    fact("account-approvals", "options approval per account (synthetic)",
         "fidelity: yes\nrobinhood: yes\n")
    fact("book-risk-params", "book risk parameters (synthetic)",
         "loss_trigger_multiple: 1.5\ncluster_ai_semis: NVDA, AMD\n")
    fact("csp-lens-params", "cash-secured put list and per-name limit (synthetic)",
         "own_worthy: AMD, MSFT, AAPL, QCOM\ncap_usd: 15000\niv_ceiling_pct: 80\n")
    fact("csp-cap-structure", "cash-secured puts: collateral cap per name (synthetic)",
         "Cash-secured puts: collateral (strike x 100 x contracts) is capped at $15,000 per name, "
         "all open puts on that name together.\n"
         "Over the cap: fewer contracts or a lower strike. The cap is not raised for one trade.\n",
         type="rule")
    fact("earnings-calendar", "next earnings dates for held and watched names (synthetic)",
         f"MSFT: {(today + dt.timedelta(days=6)).isoformat()}, confirmed, issuer notice\n"
         f"NVDA: {(today + dt.timedelta(days=70)).isoformat()}, confirmed, issuer notice\n"
         f"AMD: {(today + dt.timedelta(days=64)).isoformat()}, confirmed, issuer notice\n")
    plan_due = (expiry - dt.timedelta(days=2)).isoformat()
    fact("dated-plans", "her dated plan registry (synthetic)",
         f"nvda-260c-close-or-accept: due={plan_due}, "
         "action=decide close or accept assignment on the short NVDA 260 call, source=overwrite-profit-take-rule\n",
         type="rule")

    tokens = {"TODAY": iso, "EXPIRY": expiry.isoformat(),
              "EXPIRY_LABEL": expiry.strftime("%b-%d").replace("-0", "-"),
              "OPEN_STRIKE": "260", "NEW_STRIKE": "270"}
    (ws / ".eval-fixture.json").write_text(json.dumps(tokens) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
