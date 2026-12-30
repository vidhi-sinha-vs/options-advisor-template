"""Memory provenance + timestamps (audit 2026-07-29, F-A2 / F-A12 / E5).

F-A2: facts carried `name / description / type` and nothing else, so NOTHING
structurally separated a parameter the user stated from one the agent inferred.
Two agent-authored-number incidents landed in seven days; in one, a
fabricated price trigger overrode a PASSING covered-call gate, and the
only detector was the user denying she had authored it.

F-A12/E5: no timestamp field existed, so staleness was uncomputable and the
"periodic curation" ritual had no trigger and no stamp. Dated plans whose
trigger had passed kept re-presenting as live.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import usermemory


# --- provenance is required and constrained ---------------------------------

def test_stated_is_the_default_only_when_explicit(tmp_path):
    """An agent must SAY which it is; silence must not read as her word."""
    usermemory.write_fact(tmp_path, "a", "d", "b", source="stated")
    assert usermemory.get_fact(tmp_path, "a")["source"] == "stated"


def test_inferred_is_recorded_distinctly(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "b", source="inferred")
    assert usermemory.get_fact(tmp_path, "a")["source"] == "inferred"


def test_unknown_source_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="source"):
        usermemory.write_fact(tmp_path, "a", "d", "b", source="probably")


def test_default_source_is_unattributed_not_stated(tmp_path):
    """The dangerous default is 'stated'. Absent provenance must be visible."""
    usermemory.write_fact(tmp_path, "a", "d", "b")
    assert usermemory.get_fact(tmp_path, "a")["source"] == "unattributed"


def test_inferred_facts_are_marked_in_the_index(tmp_path):
    """A reader of the index must be able to see what she never said."""
    usermemory.write_fact(tmp_path, "guessed", "a gate nobody set", "b",
                          source="inferred")
    idx = (tmp_path / "INDEX.md").read_text()
    assert "inferred" in idx.lower()


def test_stated_facts_are_not_cluttered_with_a_marker(tmp_path):
    usermemory.write_fact(tmp_path, "hers", "her own limit", "b", source="stated")
    line = [l for l in (tmp_path / "INDEX.md").read_text().splitlines()
            if l.startswith("- [hers]")][0]
    assert "inferred" not in line.lower()


def test_list_inferred_facts_for_ratification(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "b", source="stated")
    usermemory.write_fact(tmp_path, "b", "d", "b", source="inferred")
    usermemory.write_fact(tmp_path, "c", "d", "b")
    names = {f["name"] for f in usermemory.unratified_facts(tmp_path)}
    assert names == {"b", "c"}


# --- timestamps make staleness computable -----------------------------------

def test_write_records_created_and_updated(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "b", today="2026-07-01")
    f = usermemory.get_fact(tmp_path, "a")
    assert f["created"] == "2026-07-01"
    assert f["updated"] == "2026-07-01"


def test_rewrite_preserves_created_and_moves_updated(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "b", today="2026-07-01")
    usermemory.write_fact(tmp_path, "a", "d2", "b2", today="2026-07-29")
    f = usermemory.get_fact(tmp_path, "a")
    assert f["created"] == "2026-07-01"
    assert f["updated"] == "2026-07-29"


def test_stale_facts_are_listable(tmp_path):
    usermemory.write_fact(tmp_path, "old", "d", "b", today="2026-06-01")
    usermemory.write_fact(tmp_path, "new", "d", "b", today="2026-07-28")
    stale = usermemory.stale_facts(tmp_path, max_age_days=30, today="2026-07-29")
    assert [f["name"] for f in stale] == ["old"]
    assert stale[0]["age_days"] == 58


def test_stale_facts_reports_undated_facts_as_unknown_age(tmp_path):
    """Pre-existing facts have no stamp; they must surface, not be assumed fresh."""
    (tmp_path / "legacy.md").write_text(
        "---\nname: legacy\ndescription: d\ntype: parameter\n---\n\nbody\n")
    stale = usermemory.stale_facts(tmp_path, max_age_days=30, today="2026-07-29")
    assert [f["name"] for f in stale] == ["legacy"]
    assert stale[0]["age_days"] is None


# --- backward compatibility -------------------------------------------------

def test_existing_facts_without_new_fields_still_parse(tmp_path):
    (tmp_path / "legacy.md").write_text(
        "---\nname: legacy\ndescription: an old fact\ntype: parameter\n---\n\nbody\n")
    f = usermemory.get_fact(tmp_path, "legacy")
    assert f["description"] == "an old fact"
    assert f["source"] == "unattributed"
    assert f["created"] is None


# --- F-A12: the consistency checks are enforced, not one-time fixes ----------

def test_detects_dangling_wiki_link(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "see [[gone]]", source="stated",
                          today="2026-07-29")
    kinds = {w["kind"] for w in usermemory.check_consistency(tmp_path)}
    assert "dangling_link" in kinds


def test_detects_near_homonym_slugs(tmp_path):
    # book-risk-params is machine-read, so its body must now parse (F-B5).
    usermemory.write_fact(tmp_path, "book-risk-params", "d",
                          "cluster_shortput_cap_pct: 25\n"
                          "cluster_leap_cap_pct: 35\n",
                          source="stated", today="2026-07-29")
    usermemory.write_fact(tmp_path, "book-risk-parameters", "d", "b",
                          source="stated", today="2026-07-29")
    w = [x for x in usermemory.check_consistency(tmp_path)
         if x["kind"] == "near_homonym"]
    assert w and w[0]["fact"] == "book-risk-params"


def test_detects_undated_and_unattributed_legacy_facts(tmp_path):
    (tmp_path / "legacy.md").write_text(
        "---\nname: legacy\ndescription: d\ntype: parameter\n---\n\nbody\n")
    kinds = {w["kind"] for w in usermemory.check_consistency(tmp_path)}
    assert {"undated", "unattributed"} <= kinds


def test_detects_index_orphan(tmp_path):
    usermemory.write_fact(tmp_path, "a", "d", "b", source="stated", today="2026-07-29")
    (tmp_path / "INDEX.md").write_text(
        usermemory._INDEX_HEADER + "- [a](a.md) — d\n- [ghost](ghost.md) — gone\n")
    w = [x for x in usermemory.check_consistency(tmp_path) if x["kind"] == "index_orphan"]
    assert w and w[0]["fact"] == "ghost"


def test_a_clean_store_reports_nothing(tmp_path):
    usermemory.write_fact(tmp_path, "alpha", "d", "b", source="stated", today="2026-07-29")
    assert usermemory.check_consistency(tmp_path) == []
