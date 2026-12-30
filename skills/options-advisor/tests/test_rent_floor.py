"""Rent floor read from her fact (audit 2026-11-24, F-C7; owner review 2026-10-11).

Doctrine under test: the floor had TWO operative statements in one fact — a
floating "2x the cash yield" header and a later ruling that
pinned it. The parser read only the first, so for one session the
floor was applied at the wrong value across five turns. One operative line:
when the fact pins a floor, the pin wins and the derivation is not consulted;
a fact that states neither stays unreadable, never guessed.
All fixtures synthetic.
"""
import usermemory
from screener import _rent_floor_from_memory


def _fact(tmp_path, body):
    usermemory.write_fact(str(tmp_path), "overwrite-entry-floor", "rent floor and pacing (synthetic)",
                          body, source="stated", today="2026-11-24")
    return str(tmp_path)


def test_a_pinned_floor_wins_over_the_derivation(tmp_path):
    mem = _fact(tmp_path, "rent_floor_pct: 8.0 (PINNED, her ruling)\n"
                          "rent_floor_multiple: 2.0 x cash yield\n"
                          "cash_yield_reference: banner 3.60% today\n")
    floor, note = _rent_floor_from_memory(mem)
    assert floor == 8.0                      # not 2.0 x 3.6 = 7.2
    assert "pinned" in note.lower() and "overwrite-entry-floor" in note


def test_the_derivation_still_works_when_nothing_is_pinned(tmp_path):
    mem = _fact(tmp_path, "rent_floor_multiple: 2.0 x cash yield\n"
                          "cash_yield_reference: banner 3.75% today\n")
    floor, note = _rent_floor_from_memory(mem)
    assert floor == 7.5
    assert "2.0x cash 3.75%" in note


def test_an_unparseable_pin_is_unreadable_not_a_fallback(tmp_path):
    """A pin line that is present but malformed must not silently fall back to
    the derivation it was written to supersede."""
    mem = _fact(tmp_path, "rent_floor_pct: eight percent\n"
                          "rent_floor_multiple: 2.0 x cash yield\n"
                          "cash_yield_reference: banner 3.60% today\n")
    floor, note = _rent_floor_from_memory(mem)
    assert floor is None
    assert "rent_floor_pct" in note


def test_neither_line_is_unavailable_naming_the_fact(tmp_path):
    floor, note = _rent_floor_from_memory(_fact(tmp_path, "pacing only\n"))
    assert floor is None and "overwrite-entry-floor" in note


def test_missing_fact_is_unavailable(tmp_path):
    floor, note = _rent_floor_from_memory(str(tmp_path))
    assert floor is None and "not found" in note
