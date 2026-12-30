#!/usr/bin/env python3
"""Size the dollar caps from YOUR account value.

    .venv/bin/python starter/derive_caps.py --account-value 80000            # show only
    .venv/bin/python starter/derive_caps.py --account-value 80000 --write    # also record them

A dollar cap only means something next to one account, so this template ships
none. It ships SHARES of the account instead (the table below, the same one
`reference/RISK-LEVELS.md` states) and this script turns them into dollars for
the account value you give it: the live value of the account you trade options
in.

`--write` records the result in three memory facts, all gitignored bodies:

    risk-caps            every cap in dollars, with the basis it was sized on
    csp-lens-params      `cap_usd`  -> the per-name collateral cap
    spread-lens-params   `max_loss_usd` and `max_loss_usd_single_name` -> the
                         Level-3 per-trade cap

They are written `source="inferred"`: sized by arithmetic from defaults, not
something you said. They stay flagged until you confirm them (`/setup` does
that). Nothing but those three lines is touched in the two lens facts, so your
own names and ceilings survive a re-run. Re-run after a portfolio refresh when
the account value has moved and you want the pins current.

The account value is typed here and written only to a gitignored fact body. It
is never printed into a tracked file.

`--unit-pct` changes the one knob: the RISK UNIT, the share of the account one
Level-3 defined-risk trade may lose. Every loss cap is a multiple of it.
"""
import argparse
import math
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "options-advisor" / "scripts"))

import usermemory  # noqa: E402

MEMORY = ROOT / "memory"

# The risk unit: percent of the live options-account value. A starter default, a
# house convention and not evidence-backed; it matches the 1% single-position
# line the bearish sleeve already uses (`bear_single_max_loss_pct`).
UNIT_PCT_DEFAULT = 1.0

# (key, label, share) — COLLATERAL lines, as a percent of the account value.
# 20 and 40 are the cash-secured-put caps (`csp-cap-structure`). The three small-
# sleeve lines keep the original ladder's 2 : 3 : 3 proportions.
COLLATERAL_PCT = (
    ("per_name_collateral", "Cash-secured puts: collateral per name", 20.0),
    ("total_collateral", "Cash-secured puts: total collateral", 40.0),
    ("full_size_threshold", "A name is FULL-SIZE above this collateral", 7.5),
    ("small_sleeve_position", "Small sleeve: collateral per position", 5.0),
    ("small_sleeve_total", "Small sleeve: total collateral", 7.5),
)

# (key, label, multiple) — LOSS caps, as multiples of the risk unit.
LOSS_UNITS = (
    ("learning_position", "Level 2: one learning position, max loss", 0.5),
    ("l3_per_trade", "Level 3: max loss per trade", 1.0),
    ("l3_weekly", "Level 3: max new risk per week", 2.0),
    ("l3_correlated", "Level 3: correlated max-loss in one sector", 2.0),
    ("l4_per_trade", "Level 4: max loss per trade", 1.5),
    ("l4_weekly", "Level 4: max new risk per week", 3.0),
    ("l34_combined", "Levels 3+4: combined open max-loss", 5.0),
    ("l5_per_trade", "Level 5: max loss per trade", 2.5),
    ("l5_weekly", "Level 5: max new risk per week", 4.0),
)

CAPS_FACT = "risk-caps"
CAPS_DESCRIPTION = (
    "Dollar caps for the risk ladder and the put and spread lenses, sized from the live "
    "options-account value by starter/derive_caps.py. Figures are in the body only. "
    "Re-run the script when the account value has moved."
)


def derive(account_value, unit_pct=UNIT_PCT_DEFAULT):
    """{key: whole dollars}, every cap rounded DOWN (a cap is a ceiling)."""
    if not (isinstance(account_value, (int, float)) and math.isfinite(account_value)
            and account_value > 0):
        raise ValueError("account value must be a positive number")
    if not (isinstance(unit_pct, (int, float)) and math.isfinite(unit_pct) and 0 < unit_pct <= 100):
        raise ValueError("unit percent must be above 0 and at most 100")
    unit = account_value * unit_pct / 100.0
    caps = {key: math.floor(account_value * pct / 100.0 + 1e-9) for key, _, pct in COLLATERAL_PCT}
    caps.update({key: math.floor(unit * mult + 1e-9) for key, _, mult in LOSS_UNITS})
    return caps


def table(caps, unit_pct=UNIT_PCT_DEFAULT):
    lines = []
    for key, label, pct in COLLATERAL_PCT:
        lines.append(f"{key}: {caps[key]}    # {label} ({pct:g}% of account)")
    for key, label, mult in LOSS_UNITS:
        lines.append(f"{key}: {caps[key]}    # {label} ({mult:g} x risk unit)")
    return "\n".join(lines)


def caps_body(account_value, caps, unit_pct, today):
    return (
        f"# Sized by starter/derive_caps.py on {today}. Do not edit by hand: re-run the script,\n"
        f"# or change a figure and say why on its line.\n"
        f"basis_account_value: {account_value:g}\n"
        f"risk_unit_pct: {unit_pct:g}\n"
        f"{table(caps, unit_pct)}\n"
    )


def set_keys(body, values):
    """Replace the value of each `key:` line in a key/value fact body, keeping
    every other line (comments, the user's own names) exactly as it is. A key
    with no line yet is appended."""
    out, seen = [], set()
    for line in body.splitlines():
        m = re.match(r"^(\s*)([A-Za-z_]+)(\s*:\s*)", line)
        if m and not line.lstrip().startswith("#") and m.group(2) in values:
            key = m.group(2)
            out.append(f"{m.group(1)}{key}{m.group(3)}{values[key]}")
            seen.add(key)
        else:
            out.append(line)
    out.extend(f"{key}: {values[key]}" for key in values if key not in seen)
    return "\n".join(out)


def write(memory_dir, account_value, unit_pct=UNIT_PCT_DEFAULT, today=None):
    """Record the caps. Returns the names of the facts written."""
    today = str(today or date.today().isoformat())
    caps = derive(account_value, unit_pct)
    lens = {
        "csp-lens-params": {"cap_usd": caps["per_name_collateral"]},
        "spread-lens-params": {"max_loss_usd": caps["l3_per_trade"],
                               "max_loss_usd_single_name": caps["l3_per_trade"]},
    }
    # Read both lens facts BEFORE writing anything, so a missing one stops the
    # run with nothing half-written.
    existing = {}
    for name in lens:
        fact = usermemory.get_fact(str(memory_dir), name)
        if fact is None or fact.get("archived"):
            raise SystemExit(f"fact {name!r} is not in memory/ — run starter/seed.py first")
        existing[name] = fact
    usermemory.write_fact(str(memory_dir), CAPS_FACT, CAPS_DESCRIPTION,
                          caps_body(account_value, caps, unit_pct, today),
                          type="parameter", source="inferred", today=today)
    for name, values in lens.items():
        fact = existing[name]
        usermemory.write_fact(str(memory_dir), name, fact["description"],
                              set_keys(fact["body"], values), type=fact["type"],
                              source="inferred", today=today)
    return [CAPS_FACT, *lens]


def _number(text):
    return float(text.replace("$", "").replace(",", "").replace("_", ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--account-value", required=True, type=_number,
                    help="live value of the account you trade options in, in dollars")
    ap.add_argument("--unit-pct", type=float, default=UNIT_PCT_DEFAULT,
                    help=f"risk unit as a percent of the account (default {UNIT_PCT_DEFAULT:g})")
    ap.add_argument("--write", action="store_true", help="record the caps in memory/")
    args = ap.parse_args(argv)
    try:
        caps = derive(args.account_value, args.unit_pct)
    except ValueError as exc:
        ap.error(str(exc))
    print(f"Risk unit: {args.unit_pct:g}% of the account. Caps in whole dollars, rounded down:\n")
    print(table(caps, args.unit_pct))
    if not args.write:
        print("\nNothing written. Add --write to record these.")
        return 0
    names = write(MEMORY, args.account_value, args.unit_pct)
    print(f"\nWrote {', '.join(names)} (source: inferred — confirm them in /setup).")
    csp = usermemory.get_fact(str(MEMORY), "csp-lens-params")
    if re.search(r"^own_worthy:\s*SPY\s*$", csp["body"], re.M):
        print("Note: csp-lens-params still lists the placeholder name. Set your own "
              "`own_worthy` names before reading the put lens.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
