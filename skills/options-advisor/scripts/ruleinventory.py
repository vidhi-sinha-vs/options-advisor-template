"""Every standing rule of hers that bears on a new call, put or roll — and what
the checks in `advise` do with it.

WHY THIS EXISTS. Six fresh-context reviews in a row each found a rule of hers
that a result could read as passing without. After the fifth, the bar moved
from "code enforces every rule" to "code enforces or DECLARES every rule" —
but the list of declared rules (`advise._NOT_APPLIED`) was kept by hand with
nothing tying it to where her rules are written, and the sixth review found
three omissions in one pass. This is the tie: one row per rule, each saying
which of four things is true of it, and `tests/test_ruleinventory.py` holds
the table to her files and to the code.

    enforced   code turns a result into a non-pass when the rule is broken.
               `where` is the status a search row or a gate break carries.
    declared   no code tests it; every result it bears on LISTS it
               (`not_applied`), says how to settle it, and `advise.record`
               refuses a proposal with no verdict on it. `where` is its rule
               id in `advise._NOT_APPLIED`.
    stricter   code enforces a narrower or older form than her words: it can
               turn down a trade she would allow, never the reverse. `where`
               is the status; `note` says what differs. Each is a change for
               the builder to make on her word, not a gap in what passes.
    said       not a test of a trade: a line the answer carries, an
               order-entry habit, a rule about how she changes her level, or
               a preference. `where` says which.

THE SCOPE is the structures `advise` covers: a covered call, a call against a
long-dated call, a cash-secured put, and a roll's new short leg. Buying a
long-dated call, a share lot and a spread are refused as `unsupported` — and
that result declares that NOTHING was applied (`advise._NOTHING_RAN`).

HER RULES ARE WRITTEN IN TWO PLACES. `reference/RISK-LEVELS.md` is tracked, so
each row from it carries a `quote` that must appear in the file word for word,
and every rule-bearing line of the in-scope sections must be covered by a row
(a line added to the file fails the test until it is listed here). Her memory
facts are not tracked: a row from one names the fact (the name must be in the
tracked `memory/INDEX.md`) and says the rule in general words — never a
figure, a position or a rule about one named holding. A rule about ONE name
lives in a fact that names it; those are covered by a single declared row
(`standing_rules_for_this_name`), which lists the facts found for the symbol.

Built 2026-11-27 from a line-by-line read of the sources against the code.
"""

RISK_LEVELS = "reference/RISK-LEVELS.md"
# The file the inventory was last read against, whole. ANY change to it — a
# sentence added to a line, a rule in another section — fails the test until
# the change has been read against this table and `advise._NOT_APPLIED`.
REVIEWED_ON = "2026-11-27"
REVIEWED_SHA256 = "0c06ae6912b2ca569f7e37599e51cd8d6a83f303c11a989a8ecc6667007afb8a"  # template: personal history and dollar caps removed; no rule logic changed
KINDS = ("call", "pmcc", "put", "roll")
HOWS = ("enforced", "declared", "stricter", "said")
_ALL = KINDS
_CALLS = ("call", "pmcc")
_PUT = ("put",)


def _r(id_, source, quote, kinds, how, where, note=""):
    return {"id": id_, "source": source, "quote": quote, "kinds": tuple(kinds), "how": how,
            "where": where, "note": note}


def _rl(id_, quote, kinds, how, where, note=""):
    return _r(id_, RISK_LEVELS, quote, kinds, how, where, note)


def _fact(id_, fact, kinds, how, where, note=""):
    return _r(id_, f"fact {fact}", "", kinds, how, where, note)


RULES = [
    # ------------------------------------------------- RISK-LEVELS.md, outside the six sections
    _rl("level_is_a_ceiling", "The level is a ceiling, not a target", _ALL, "said",
        "framing: she may always trade below her level"),
    _rl("overwrite_a_long_call_when_momentum_breaks", "Overwrite (PMCC) per the overwrite rules "
        "when momentum breaks with elevated IV", ("pmcc",), "said",
        "when she considers a call over a long call; the trend, premium and breakeven checks "
        "decide whether one passes"),
    # ------------------------------------------------- RISK-LEVELS.md, Level 1
    _rl("level_1_no_new_trades", "Manage existing positions only (roll, close, take assignment). "
        "No new trades.", _ALL, "enforced", "level_1_no_new_trades",
        "a roll's new leg manages what is open and is not stopped"),
    _rl("level_1_no_new_risk", "$0 new risk.", _ALL, "enforced", "level_1_no_new_trades"),
    _rl("level_1_reduce_only_semis", "Reduce-only on semis.", _ALL, "enforced",
        "level_1_no_new_trades", "Level 1 takes no new trade in any sector"),
    _rl("when_to_be_at_a_level", "**When to be here:**", _ALL, "said",
        "guidance for her own declaration; the risk-off condition is its own gate below"),
    # ------------------------------------------------- Level 2
    _rl("puts_on_names_she_would_own", "Cash-secured puts on names you'd hold long-term",
        _PUT, "enforced", "not_in_put_view", "her own-worthy list, read by the scan"),
    _rl("level_2_sizing_heading", "**Sizing (COLLATERAL-PRIMARY", _PUT, "said",
        "a heading; its three numbered lines are the rules"),
    _rl("total_put_collateral_cap", "**Total short-put collateral ≤ 40% of live account value**",
        _PUT, "declared", "total_put_collateral_cap"),
    _rl("per_name_put_cap", "**Per name ≤ 20% of live account value**", _PUT, "enforced",
        "over_name_cap", "tested at the figure PINNED in fact csp-lens-params, every open put "
        "on the name counted at every account; nothing re-derives the pin from the live value"),
    _rl("per_name_limit_on_the_live_value", "(indexed to the account, replaces the earlier "
        "fixed-dollar cap)", _PUT, "declared", "total_put_collateral_cap",
        "that entry says the per-name test used the pinned figure, and how to re-derive it"),
    _rl("full_size_names_and_small_sleeve", "**Name count is two-tier:**", _PUT, "declared",
        "full_size_names_and_small_sleeve"),
    _rl("puts_in_different_sectors", "Still **preferably in different sectors**", _PUT, "said",
        "a preference; the hard form is the cluster cap and the concentration line"),
    _rl("puts_are_cash_secured", "Cash is the physical ceiling: CSPs are cash-secured", _PUT,
        "enforced", "over_buying_power", "one row at a time; untested is not_tested_buying_power"),
    _rl("puts_fit_together", "so the caps never exceed free cash", _PUT, "declared",
        "rows_tested_one_at_a_time", "a search of several names tests each put alone; whether "
        "two of them fit the cash and the cluster cap together is declared on every row"),
    _rl("put_caps_canonical_source", "Canonical source: the `csp-cap-structure` memory fact.",
        _PUT, "said", "a pointer to where the caps live"),
    _rl("level_2_no_new_semis", "No new semis positions while an existing semis CSP is "
        "at-the-money or in-the-money.", _PUT, "declared",
        "no_new_semis_while_a_semis_put_is_in_the_money",
        "listed below Level 3 only: by her ruling it does not bind at Level 3"),
    # ------------------------------------------------- Level 3
    _rl("level_3_strategies", "Sell rich IV (>60%) only via spreads on non-wheelable names",
        _PUT, "enforced", "not_in_put_view", "a non-wheelable name is not on the put list"),
    _rl("level_3_nothing_naked", "Never naked exposure beyond CSPs.", _CALLS, "enforced",
        "no_capacity", "a call is offered only against shares or a long call that back it"),
    _rl("level_3_defined_risk_sizing", "Max loss per trade ≤ your L3 per-trade cap (`l3_per_trade`).", (), "said",
        "sizing for defined-risk spreads, which these checks refuse as unsupported"),
    _rl("level_3_sector_concentration", "At most 1 new trade in a sector where you already "
        "have an open position", _PUT, "declared", "sector_concentration",
        "new exposure only: calls over shares or a long call are bound by the ticket caps"),
    # ------------------------------------------------- market-condition gates
    _rl("panic_day_no_buy_back", "Don't **buy back** short premium that day.", ("roll",),
        "declared", "panic_day_no_buy_back"),
    _rl("panic_day_selling_at_level_3_up", "Selling premium OK at L3+", _ALL, "declared",
        "panic_day_no_new_premium_below_level_3", "listed below Level 3 only"),
    _rl("rich_iv_on_wheelable_names", "plain CSPs allowed at any IV, no ceiling", _PUT, "enforced",
        "over_iv_ceiling", "her ceiling in fact csp-lens-params"),
    _rl("state_the_expected_move_at_entry", "State the 30-day expected move and collateral at "
        "entry", _PUT, "said", "stated by code on every put result and search row, with the "
        "price one sigma down, whatever the IV (advise._put_move_line) — so no threshold of "
        "hers is restated"),
    _rl("low_iv_pays_poorly", "selling premium pays poorly", _ALL, "said",
        "an observation; thin premium is a caution on the size"),
    _rl("earnings_within_expiry", "Counts as +1 level: an earnings-spanning trade at L3 sizing "
        "requires you to be at L4", _ALL, "declared", "earnings_within_expiry",
        "whether it covers a covered call is hers to rule"),
    _rl("gap_day_first_30_minutes", "No new orders. Spreads fill terribly at the open", _ALL,
        "declared", "gap_day_first_30_minutes", "left out when the clock settles it"),
    _rl("broad_risk_off", "Drop to L1 for the day regardless of declared level", _ALL,
        "declared", "risk_off_day"),
    # ------------------------------------------------- moving between levels
    _rl("standing_level", "**Your declared level is the standing level.**", _ALL, "said",
        "how her level is read (fact weekly-risk-level); a rule about the level, not a trade"),
    _rl("auto_demotion", "two consecutive max-loss trades → drop 2 levels for 2 weeks.", _ALL,
        "declared", "auto_demotion"),
    _rl("promotion", "a full quarter of net-positive results at your current level", _ALL,
        "said", "a rule about raising her default level"),
    # ------------------------------------------------- execution rules
    _rl("limit_orders_near_the_mid", "Work limit orders near the mid", _ALL, "said",
        "an order-entry habit"),
    _rl("exit_rules_before_entry", "Exit rules written before entry", _PUT, "declared",
        "exit_rules_before_entry"),
    _rl("resting_buy_back_at_entry", "a resting GTC buy-to-close is placed at entry", _CALLS,
        "declared", "resting_buy_back"),
    _rl("underwater_long_call_recap", "only at a strike **at or above the package breakeven**",
        ("pmcc",), "stricter", "below_breakeven",
        "her fact amends this to a test of the pair in every assignment branch, on the live "
        "mark; the code runs the older strike-against-breakeven test on the stored mark. The "
        "amended rule is declared (pmcc_recap_rule_as_amended); untested is "
        "not_tested_breakeven. Judged on the stored mark, so a stale mark above the basis "
        "leaves this older test unapplied — the declared entry covers that case. This file "
        "and the fact disagree: hers to reconcile"),
    _rl("log_every_trade", "Log every trade", _ALL, "said", "record keeping (the ledger)"),

    # ------------------------------------------------- her facts: call-writing
    _fact("ticket_caps", "overwrite-entry-floor", _CALLS, "enforced", "over_pacing_cap",
          "weekly, daily, open and per-cluster; a cap on file that could not be counted or "
          "read is not_tested_pacing"),
    _fact("rent_floor", "overwrite-entry-floor", _CALLS, "stricter", "under_rent_floor",
          "applied to every call; her exemption for a re-write of a call that has just closed "
          "is not tested, and the break says so. A floor line on file that cannot be read is "
          "not_tested_rent_floor"),
    _fact("iv_percentile_read_first", "overwrite-entry-floor", _CALLS, "enforced",
          "not_tested_iv_percentile"),
    _fact("iv_percentile_under_its_floor", "overwrite-entry-floor", _CALLS, "said",
          "a caution on the size, by her words never a gate; no smaller size is computed"),
    _fact("contracts_inside_the_coverage_range", "overwrite-entry-floor", _CALLS, "enforced",
          "over_contracts_available"),
    _fact("coverage_bound_at_the_first_tranche", "ivp-coverage-binding", _CALLS, "enforced",
          "coverage_bound"),
    _fact("no_add_on_past_her_loss_line", "overwrite-add-on-guard", _CALLS, "enforced",
          "blocked_open_loss_line", "untested is not_tested_loss_line"),
    _fact("roll_budget", "overwrite-roll-budget", ("roll",), "declared", "roll_budget"),
    _fact("roll_terms", "overwrite-roll-budget", ("roll",), "declared", "roll_terms",
          "for a credit or close to it, and never into or past an earnings date"),
    _fact("band_pricing_layout", "overwrite-band-pricing-rule", _CALLS, "said",
          "how a proposal is laid out: the far strike and the band strike side by side"),
    _fact("posture_sets_the_band", "overwrite-band-pricing-rule", _CALLS, "enforced",
          "outside_band"),
    _fact("pmcc_recap_rule_as_amended", "pmcc-underwater-recap-rule", ("pmcc",), "declared",
          "pmcc_recap_rule_as_amended", "also carries her narrower band for such a call and "
          "the basis attribution"),
    _fact("freed_capacity_line", "freed-capacity-readout-line", _ALL, "said",
          "a readout line"),
    _fact("slow_downtrend_partial_only", "overwrite-lens-downtrend-ruling", _CALLS, "enforced",
          "rejected"),
    _fact("strike_selection_preferences", "overwrite-strike-selection", _CALLS, "said",
          "a preference, and the skill's own judgement step"),
    _fact("how_she_picks_names_and_put_strikes", "selection-method", _PUT, "said",
          "her own screening style and conviction inputs; by the fact's own words the gates "
          "are unchanged by it"),
    # ------------------------------------------------- her facts: accounts and standing answers
    _fact("options_approval", "account-approvals", _ALL, "enforced", "not_approved_account",
          "a call or a put; approvals on file and unreadable count as not approved"),
    _fact("assignment_ruling_per_account", "assignment-rulings", _ALL, "enforced", "rejected",
          "no line for the account is asked (incomplete), never assumed"),
    _fact("account_roles", "account-roles", _ALL, "declared", "standing_rules_for_this_name",
          "the how of that entry reads the account's role"),
    _fact("own_print_only_event_window", "fw12-own-print-only", _ALL, "enforced", "rejected",
          "peer earnings are a readout line by her ruling"),
    _fact("monthly_target_is_a_measuring_stick", "monthly-networth-target", _ALL, "said",
          "a ban on a reason; no check reads the target"),
    # ------------------------------------------------- her facts: puts and the book
    _fact("put_caps_count_every_account", "csp-cap-structure", _PUT, "enforced", "over_name_cap"),
    _fact("campaign_cash_first", "csp-cap-structure", _PUT, "declared", "campaign_cash_first"),
    _fact("put_list_and_exclusions", "csp-lens-params", _PUT, "enforced", "not_in_put_view"),
    _fact("no_put_into_a_fast_decline", "csp-iv-ceiling", _PUT, "enforced", "rejected"),
    _fact("cluster_short_put_cap", "book-risk-params", _PUT, "enforced", "over_cluster_cap",
          "enforced only once its cap_basis line states the account value it is measured "
          "against; with none it is unavailable and declared (cluster_cap_basis). A name in "
          "no cluster is said as a caution"),
    _fact("cluster_cap_basis", "book-risk-parameters", _PUT, "declared", "cluster_cap_basis"),
    _fact("level_3_lines_govern_at_level_3", "risk-level-framework", _ALL, "enforced",
          "level_1_no_new_trades", "her level is read from fact weekly-risk-level and picks "
          "which concentration line is listed"),
    # ------------------------------------------------- one row for every rule about ONE name
    _r("rules_about_one_name", "her facts that name the symbol", "", _ALL, "declared",
       "standing_rules_for_this_name", "an exclusion, a delta cap or band of its own, a contract "
       "limit, a ruling to leave a name idle: none is read by a check, so the facts that name "
       "the symbol are listed on every result. A put exclusion is also enforced by the "
       "own-worthy list"),
]

# statuses a single-trade check (`advise.gate`) reports that a search row does not
GATE_ONLY_STATUSES = ("under_rent_floor", "over_contracts_available")


def by_id():
    return {r["id"]: r for r in RULES}


def declared():
    """{`_NOT_APPLIED` rule id: [inventory ids]} — what each declared entry stands for."""
    out = {}
    for r in RULES:
        if r["how"] == "declared":
            out.setdefault(r["where"], []).append(r["id"])
    return out


def facts_changed_since_review(memory_dir):
    """{"changed": [...], "missing": [...]} — her facts this table names whose
    `updated:` date is after `REVIEWED_ON`, and the ones not on file.

    Her facts are private and machine-local, so no tracked test can be tied to
    them: this is the tie, run where they are (the session-end sweep prints it).
    A fact that changed after the review may state a rule this table and the
    checks no longer match — re-read it, then move `REVIEWED_ON`. Known limit:
    a fact rewritten ON the review day reads as unchanged (dates carry no time)."""
    import re
    from pathlib import Path
    changed, missing = [], []
    for name in fact_names():
        f = Path(str(memory_dir)) / f"{name}.md"
        if not f.exists():
            missing.append(name)
            continue
        m = re.search(r"(?m)^updated:\s*(\d{4}-\d{2}-\d{2})", f.read_text(errors="ignore")[:4000])
        if not m or m.group(1) > REVIEWED_ON:
            changed.append(name)        # no readable date counts as changed: unknown is not "same"
    return {"changed": changed, "missing": missing}


def fact_names():
    return sorted({r["source"][len("fact "):] for r in RULES if r["source"].startswith("fact ")})
