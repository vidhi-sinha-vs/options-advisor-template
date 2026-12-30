"""Privacy gate tests (audit 2026-07-29, F-A1).

Fixtures are SYNTHETIC by design — structurally identical to the real leaks
this gate was built for, but none of them are hers. A privacy test must not
itself be a new tracked copy of the data it protects.

The rule these enforce is USAGE-TRACKING.md:28-29 + METRICS.md guardrail 3 +
the 2026-07-24 audit's standing rule: never put account values, net worth,
position sizes, or dollar P&L into a synced channel. Rule-cap dollars and
public-company figures stay.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

from privacy import find_violations, is_clean


# --- must BLOCK: the five real post-audit index leaks + log leaks ------------

@pytest.mark.parametrize("text", [
    "REBASED 2026-07-28 to live $188,240.60: sleeve 48.06% (cap 60%) OK",
    "account $187,432.55 (was stale $193,006)",
    "caps rebased to live $188,240",
    "account $191.4k + BP $27.9k",
    "640-sh lot backs 8 contracts",
    "total <=13% of house-wide 4,118 sh",
    "GLD Jun-2028 300C @ 110.00 (1 contract, $13,500)",
    "~$6.2k collateral",
    "moving $25k from an Apple sale",
    "realized -$4,150; $60k freed",
    "+$1,240 realized, 66.4% capture",
    "~$540k ai_semis cluster",
    "sleeve rebased to $187,432",
    "TSM 132.6sh/$47.2k",
])
def test_blocks_real_leaks(text):
    assert not is_clean(text), f"should have been flagged: {text!r}"


# --- must PASS: rule caps, percentages, public-company figures ---------------

@pytest.mark.parametrize("text", [
    "short-premium max loss stays $1,500",
    "one <= $300 max-loss learning position",
    "max 3 FULL-SIZE names (>$15k collateral) + a small sleeve <=$10k each",
    "single LEAP <=25%, total <=60%",
    "CSP collateral per name <= 20% of live account value",
    "total short-put collateral <= 40% of live account value",
    "Q1 +94% YoY, GM 44.6%, FY26 guide ~69%",
    "NVIDIA $2B equity + supply agreement through ~2030",
    "record Q3FY26 $1.81B +21% pro forma",
    "PEG 0.86, fwd P/E 39.5",
    # Real false positives caught while validating the gate against memory/INDEX.md
    "0.5x leverage flattered by one-time NVIDIA cash, net debt uncertain $0.8-1.6B",
    "GAAP op margin 14% vs 35% non-GAAP, GAAP NI $34.5M; distant #2 to AVGO ~$1.5B",
    "FY26 $8.195B +42%, Q1FY27 $2.418B +28% accelerating",
    "$25B RPO but ~80% OpenAI and only ~16% recognizable in 24mo",
    "debit priced at IV 80 vs IV 60 on the same contract",
    "strike moved 290->300 at entry; B-007 read 11.39% at fill",
    "max 7 contracts (her cap), currently 3 max",
    "2-3 SLV contracts Fri 2026-07-31",
])
def test_allows_rule_caps_and_public_figures(text):
    assert is_clean(text), f"false positive on: {text!r} -> {find_violations(text)}"


# --- shape of the finding ----------------------------------------------------

def test_violation_names_kind_and_match():
    v = find_violations("account $187,432.55 today")
    assert v, "expected a violation"
    assert v[0]["kind"] == "account_value"
    assert "187,432.55" in v[0]["match"]


def test_large_bare_amount_blocked_even_without_context_word():
    # No rule cap in this system reaches six figures.
    assert not is_clean("the position is worth $196,500")


def test_share_count_needs_three_digits():
    # Was "8 contracts on a 50 sh lot" until 2026-11-24 (F-C6): that fixture
    # carried a contract count, which the standing rule forbids and the gate
    # now refuses (see the position-count section below). What THIS test pins
    # is unchanged — the abbreviated `sh` rule starts at three digits.
    assert is_clean("on a 50 sh lot")                   # small, rule-shaped
    assert not is_clean("a 4,118 sh house-wide census")  # position size


def test_clean_text_has_no_violations():
    assert find_violations("advise: covered call on NVDA, 30-delta, IVP low") == []
    assert is_clean("")


# --- QF-014: public-company balance-sheet vocabulary ------------------------
#
# The gate blocked a company-fundamentals research file THREE times over
# the company's long-term debt. `_PUBLIC_CO` carried "net debt" but not
# "long-term debt", and carried the abbreviations FCF/EPS without their
# spelled-out forms — a plain omission, not a deliberate narrowing. Every term
# added below is either a sibling of one already present or the long form of
# an abbreviation already present.



@pytest.mark.parametrize("phrase", [
    "long-term debt of $496.9M",
    "long term debt of $496.9M",
    "total debt of $496.9M",
    "net income of $606.3M",
    "free cash flow of $965.6M",
    "$965.6M on the balance sheet",
    "the 10-K reports $496.9M",
    "operating income of $690.1M",
])
def test_public_company_balance_sheet_terms_are_not_account_values(phrase):
    assert [f for f in find_violations(phrase) if f["kind"] == "account_value"] == []


@pytest.mark.parametrize("phrase", [
    "collateral of $496,900",
    "buying power $1,250,000",
    "her sleeve is $2,500,000",
])
def test_her_own_book_still_trips_the_gate(phrase):
    """The widening must not blunt the thing the gate exists for."""
    assert [f for f in find_violations(phrase) if f["kind"] == "account_value"] != []


def test_a_bare_large_figure_with_no_reporting_context_still_trips():
    assert [f for f in find_violations("we moved $496.9M around") if f["kind"] == "account_value"] != []


# --- QF-021 (2026-08-14): GAAP-reconciliation line-item vocabulary -----------
#
# The gate blocked a research addendum TEN times over one company's
# GAAP-to-non-GAAP reconciliation items. Same family as QF-014: every added
# term is a reconciliation-table sibling of vocabulary already present, or a
# bare/spelled sibling of one. Fixtures synthetic (structurally identical to
# the blocked lines, figures changed).


@pytest.mark.parametrize("phrase", [
    "$4.2M transaction costs in the exchange",
    "$3.7M unamortized debt issuance costs",
    "offset by $3.7M forfeited interest",
    "and a $2.1M exchange discount",
    "SBC $181.3M for the full year",
    "acquired-intangibles amortization $125.7M",
    "restructuring charges of $12.4M",
    "a $3.5M intangible write-off",
    "inducement expense of $6.9M",
    "loss on debt extinguishment of $756.6M",
    "stock-based compensation of $181.3M",
    "$815M of convert principal retired",
])
def test_gaap_reconciliation_terms_are_not_account_values(phrase):
    assert [f for f in find_violations(phrase) if f["kind"] == "account_value"] == []


@pytest.mark.parametrize("phrase", [
    "collateral of $496,900",
    "buying power $1,250,000",
    "account value $2,500,000.10",
])
def test_qf021_does_not_blunt_the_book_gate(phrase):
    """QF-021's widening must leave her-book vocabulary tripping as before."""
    assert [f for f in find_violations(phrase) if f["kind"] == "account_value"] != []


# --- QF-015 (2026-08-10): comma-grouped figures without a $ sign -------------
#
# usermemory.write_fact accepted a fact description carrying a live account
# value written as "(20% of <six-figure decimal>)" — no $ sign, so `_MONEY`
# never matched and the figure was never judged. Bare comma-grouped numbers
# now qualify as money tokens; without a $ sign one reads as money when it
# carries a decimal part (broker values have cents) or book context sits
# nearby. Bare integer counts — satellites, wafers, shipments, OI — stay
# clean, because recurring false-positive blocks are themselves a defect
# (QF-014). Fixtures below are synthetic (structurally identical, not her
# numbers), per the header rule.


@pytest.mark.parametrize("text", [
    "CSP collateral cap (20% of 217,391.55)",   # the leak's exact shape
    "account 191,432.55 after the re-mark",
    "caps rebased to live 188,240",             # bare integer, but book context
    "sleeve is 196,500.12 today",
    "realized -4,150 this week",                # under the bare limit, but book context
])
def test_blocks_bare_comma_grouped_account_values(text):
    assert not is_clean(text), f"should have been flagged: {text!r}"


@pytest.mark.parametrize("text", [
    "short-premium max loss stays 1,500",             # rule cap, bare
    "a small sleeve <=$10,000 each",                  # rule cap, comma-grouped
    "SPX 6,300/6,350 call spread",                    # strikes: small, no book context
    "backlog grew to 12,400,000 recognized",          # public-co figure >= $1M
    "FCC filings total 1,200,000 satellites",         # integer unit count
    "shipments were 13,318 units in 2025",            # integer unit count
    "priced off Robinhood: delta 0.26, OI 48,783",    # public market data
    "CoWoS capacity to reach 120,000-140,000 wafers", # integer range
])
def test_bare_comma_grouped_rule_caps_and_public_figures_still_pass(text):
    assert is_clean(text), f"false positive on: {text!r} -> {find_violations(text)}"


# --- F-C6 (audit 2026-11-24): position counts --------------------------------
#
# The standing rule (reference/MEMORY.md, "Privacy") reads "never put account
# values, net worth, position sizes, share/contract counts, or dollar P&L in a
# description". The gate checked the money half only: 37 descriptions in the
# tracked, pushed index carried a contract count written as an `x<n>` after a
# strike, and small share / contract / lot counts passed because the only
# count rule started at three digits and knew only "sh"/"shares".
#
# The count idiom is NOT blanket-banned, on purpose: in the tracked usage log
# the same `x<n>` after a TOOL name means "called n times" (the commonest use
# of the token by far), and plotting code names coordinates x0/x1. A count is
# a position only when it is attached to a contract, a fill price, or an
# account label. Fixtures synthetic.

BLOCKED_COUNTS = [
    "AVGO 330C x3",                       # strike + count: the 37-leak shape
    "x2 (rollover)",                      # count + the account it sits in
    "sold the 47.5P x2 at the open",
    "330C ×3 into the print",             # typographic multiplication sign
    "short calls x4",
    "the Dec puts x2 expire Friday",
    "filled @ 4.20 x3",                   # fill price + count
    "x1 (Roth IRA)",
    "holds 26 shares in the IRA",
    "added 12.5 shares on the dip",       # fractional shares are still a size
    "opened 3 contracts",
    "2-3 contracts on Friday",
    "a starter of 2 lots",
    "1 contract at the open",
    "8 contracts on a 50 sh lot",         # the fixture retired above
]


@pytest.mark.parametrize("text", BLOCKED_COUNTS)
def test_blocks_position_counts(text):
    found = find_violations(text)
    assert [v["kind"] for v in found] == ["position_count"], \
        f"expected exactly one position_count on {text!r}, got {found}"


ALLOWED_COUNTS = [
    # the bare contract multiple, and per-contract market math
    "1 contract = 100 shares",
    "would you accept buying 100 shares at the strike?",
    "premium 3.20 x100 per contract",
    "credit 0.45 × 100 per contract",
    # multiples written the other way round
    "2x cash",
    "1.5x credit",
    "3x leverage",
    "roll for at least 1.5x the debit",
    "a credit of 1.20 x1.5 the debit paid",       # a decimal multiplier is a ratio
    # percentages
    "trim 25% of the shares",
    "close half the contracts, about 50%",
    # public-company figures (the existing _PUBLIC_CO proximity logic)
    "repurchased 12 million shares",
    "Q3 buyback retired 14.5M shares",
    "the 10-K shows 2,277,002 shares issued in the deal",
    "1.3B shares outstanding",
    # the same `x<n>` token where it is NOT attached to a contract
    "WebSearch x2, WebFetch x3",
    "skeptic pass x2 before delivery",
    "x0, x1 = left and right bar edges",
    "x86 server share gains",
    # rule caps stay legal: the gate has always allowed a cap
    "up to 4 contracts on the trigger",
    "7 contracts max",
    "no more than 2 lots per name",
    # numbers that are not counts
    "the Jan-2028 contracts must survive",
    "a 4:1 share split",
    "her 2.0 share line",
    "250-contract page limit",
    "vol gate fail IV 54, shares route",          # a number, a comma, a new clause
    "nearest-delta picks land on OI-0 contracts",  # zero is not a size
]


@pytest.mark.parametrize("text", ALLOWED_COUNTS)
def test_allows_multiples_caps_and_public_counts(text):
    assert is_clean(text), f"false positive on: {text!r} -> {find_violations(text)}"


def test_count_violation_is_distinct_from_the_money_kinds_and_names_the_rule():
    (v,) = find_violations("AVGO 330C x3")
    assert v["kind"] == "position_count"
    assert v["kind"] != "account_value"
    assert v["match"] == "x3"
    # The message says which rule was broken, in its own words.
    assert "share/contract counts" in v["why"]
    assert "MEMORY.md" in v["why"]


def test_large_share_counts_keep_their_existing_kind_and_are_reported_once():
    """The three-digit share rule predates this one; a count it already
    catches is not reported a second time under the new kind."""
    assert [v["kind"] for v in find_violations("a 640 shares position")] == ["position_size"]
    assert [v["kind"] for v in find_violations("moved 2,277,002 shares around")] == ["position_size"]


def test_a_money_leak_and_a_count_on_one_line_are_both_reported():
    kinds = sorted(v["kind"] for v in find_violations("330C x3, collateral $49,500"))
    assert kinds == ["account_value", "position_count"]


def test_seven_figure_share_count_without_reporting_context_still_trips():
    """Same shape as the money rule: scale alone does not make a figure
    public; reporting vocabulary next to it does."""
    assert not is_clean("she moved 12 million shares")
    assert not is_clean("12,000,000 shares changed hands")


def test_write_fact_refuses_a_count_in_a_description(tmp_path):
    import usermemory
    with pytest.raises(ValueError, match="privacy gate"):
        usermemory.write_fact(tmp_path, "avgo-cc", "covered call, the 330C x3 line",
                              "body", source="stated")
    assert not (tmp_path / "avgo-cc.md").exists()
    # ...and the same count is welcome in the gitignored body.
    usermemory.write_fact(tmp_path, "avgo-cc", "covered call on the long AVGO shares",
                          "330C x3, opened 3 contracts", source="stated")


def test_usage_log_refuses_a_count_but_keeps_tool_call_tallies(tmp_path):
    import usagelog
    with pytest.raises(ValueError, match="privacy gate"):
        usagelog.log_event(tmp_path, user="owner", workflow="advise", intent="roll",
                           notes="rolled the 330C x3", handled="full")
    usagelog.log_event(tmp_path, user="owner", workflow="advise", intent="roll",
                       notes="WebSearch x2, usermemory.write_fact x3", handled="full")


# --- the pre-commit scan judges ADDED lines only -----------------------------
#
# memory/INDEX.md is tracked and already carries dozens of count lines. If the
# staged scan read the whole file, the new rule would block every future
# commit of the index because of text nobody is adding. It must judge the
# lines a commit ADDS and nothing else.

def _git(repo, *args):
    import os
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
        cwd=repo, env=env, capture_output=True, text=True)


def _scan_staged(repo):
    import os
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["bash", "skills/options-advisor/scripts/privacy-scan.sh", "--staged"],
                          cwd=repo, env=env, capture_output=True, text=True)


@pytest.fixture
def scan_repo(tmp_path):
    import shutil
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    repo = tmp_path / "repo"
    dest = repo / "skills" / "options-advisor" / "scripts"
    dest.mkdir(parents=True)
    for name in ("privacy.py", "privacy-scan.sh"):
        shutil.copy(scripts / name, dest / name)
    (repo / "memory").mkdir()
    # History: an index line that predates the count rule.
    (repo / "memory" / "INDEX.md").write_text(
        "# User Memory Index\n\n- [old-fact](old-fact.md) — covered call, 330C x3, 3 contracts\n")
    assert _git(repo, "init", "-q").returncode == 0
    assert _git(repo, "add", "-A").returncode == 0
    r = _git(repo, "commit", "-q", "-m", "base")
    assert r.returncode == 0, r.stderr
    return repo


def test_staged_scan_ignores_old_count_lines_when_a_clean_line_is_added(scan_repo):
    idx = scan_repo / "memory" / "INDEX.md"
    idx.write_text(idx.read_text() + "- [new-fact](new-fact.md) — covered call on the long shares\n")
    _git(scan_repo, "add", "-A")
    r = _scan_staged(scan_repo)
    assert r.returncode == 0, r.stdout + r.stderr


def test_staged_scan_blocks_a_newly_added_count_line(scan_repo):
    idx = scan_repo / "memory" / "INDEX.md"
    idx.write_text(idx.read_text() + "- [new-fact](new-fact.md) — covered call, 420C x2\n")
    _git(scan_repo, "add", "-A")
    r = _scan_staged(scan_repo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "position_count" in r.stdout
    assert "330C" not in r.stdout, "an OLD line was judged"
