"""The ratification drain (2026-08-08, draining audit F-B7's write-only queue).

Doctrine under test:
  - `ratify_fact` is metadata-only: description and body byte-identical, and
    `updated:` untouched (a metadata stamp must not make old content read
    fresh — the staleness-by-touch defeat);
  - provenance and sign-off are separate: `ratified:` records her yes without
    laundering `source` (a research verdict never becomes "stated");
  - `created=` backfills only — an existing birthdate is never overwritten;
  - the checker follows cross-store [[path]] links to files and accepts an
    acknowledged homonym pair (mutual links + "binds").
All fixtures synthetic.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import usermemory
from usermemory import (check_consistency, get_fact, ratify_fact,
                        unratified_facts, write_fact)


def _legacy(tmp_path, name="old-fact", body="the body", desc="the desc"):
    """A pre-provenance fact: no source, no created, no updated."""
    (tmp_path / f"{name}.md").write_text(
        f"---\nname: {name}\ndescription: {desc}\ntype: parameter\n---\n\n{body}\n")


def test_ratify_corrects_provenance_without_touching_content(tmp_path):
    _legacy(tmp_path)
    f = ratify_fact(tmp_path, "old-fact", source="stated", created="2026-07-10")
    assert f["source"] == "stated"
    assert f["created"] == "2026-07-10"
    assert f["body"] == "the body" and f["description"] == "the desc"


def test_ratify_never_refreshes_updated(tmp_path):
    write_fact(tmp_path, "a-fact", "d", "b", source="inferred", today="2026-07-01")
    f = ratify_fact(tmp_path, "a-fact", ratified="2026-08-08", today="2026-08-08")
    assert f["updated"] == "2026-07-01"     # NOT 2026-08-08


def test_ratified_stamp_drains_the_queue_without_laundering_source(tmp_path):
    write_fact(tmp_path, "r-fact", "d", "b", source="research", today="2026-08-01")
    assert len(unratified_facts(tmp_path)) == 1
    f = ratify_fact(tmp_path, "r-fact", ratified="2026-08-08")
    assert f["source"] == "research"        # provenance intact
    assert unratified_facts(tmp_path) == []


def test_ratify_never_overwrites_an_existing_created(tmp_path):
    write_fact(tmp_path, "a-fact", "d", "b", source="stated", today="2026-07-05")
    f = ratify_fact(tmp_path, "a-fact", created="2026-01-01")
    assert f["created"] == "2026-07-05"


def test_ratify_unknown_fact_or_source_raises(tmp_path):
    with pytest.raises(ValueError, match="no fact"):
        ratify_fact(tmp_path, "ghost", source="stated")
    _legacy(tmp_path)
    with pytest.raises(ValueError, match="unknown source"):
        ratify_fact(tmp_path, "old-fact", source="her-word")


def test_crossstore_link_checked_as_file_not_fact(tmp_path):
    mem = tmp_path / "memory"
    mem.mkdir()
    (tmp_path / "research").mkdir()
    (tmp_path / "research" / "2026-08-04-x.md").write_text("# x\n")
    write_fact(mem, "a-fact", "d", "see [[research/2026-08-04-x.md]]",
               source="stated", today="2026-08-01")
    write_fact(mem, "b-fact", "d", "see [[research/2026-08-04-missing.md]]",
               source="stated", today="2026-08-01")
    dangling = [w for w in check_consistency(mem) if w["kind"] == "dangling_link"]
    assert len(dangling) == 1
    assert dangling[0]["target"] == "research/2026-08-04-missing.md"


def test_acknowledged_homonym_pair_stops_warning(tmp_path):
    write_fact(tmp_path, "cluster-params", "d",
               "operative fact — this one BINDS; narrative in [[cluster-parameters]]",
               source="stated", today="2026-08-01")
    write_fact(tmp_path, "cluster-parameters", "d",
               "narrative history; the live values in [[cluster-params]] bind",
               source="stated", today="2026-08-01")
    assert [w for w in check_consistency(tmp_path)
            if w["kind"] == "near_homonym"] == []


def test_unacknowledged_homonym_still_warns(tmp_path):
    write_fact(tmp_path, "cluster-params", "d", "b1", source="stated",
               today="2026-08-01")
    write_fact(tmp_path, "cluster-parameters", "d", "b2", source="stated",
               today="2026-08-01")
    assert [w for w in check_consistency(tmp_path)
            if w["kind"] == "near_homonym"]
