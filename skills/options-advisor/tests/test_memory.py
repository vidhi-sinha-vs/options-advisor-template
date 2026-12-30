"""Tests for the self-updating user-parameter memory (scripts/memory.py).

One fact per file + an always-loaded INDEX.md, mirroring the DIY 'dreaming'
pattern from cowork-deep-research.md.
"""
from usermemory import delete_fact, get_fact, list_facts, read_index, write_fact


def test_write_fact_creates_file_and_indexes_it(tmp_path):
    write_fact(tmp_path, name="max-single-name-size", description="Cap any one position at 5% of equity", body="User stated 5% hard cap on 2026-06-18.")
    fact = get_fact(tmp_path, "max-single-name-size")
    assert fact["description"].startswith("Cap any one position")
    assert "5%" in fact["body"]
    index = read_index(tmp_path)
    assert any(e["name"] == "max-single-name-size" for e in index)


def test_rewriting_same_name_updates_not_duplicates(tmp_path):
    write_fact(tmp_path, name="pref-delta", description="old", body="0.30")
    write_fact(tmp_path, name="pref-delta", description="Prefers ~0.25 delta short calls", body="0.25")
    assert len(list_facts(tmp_path)) == 1
    assert get_fact(tmp_path, "pref-delta")["description"] == "Prefers ~0.25 delta short calls"
    index = read_index(tmp_path)
    assert len([e for e in index if e["name"] == "pref-delta"]) == 1


def test_delete_fact_removes_file_and_index_line(tmp_path):
    write_fact(tmp_path, name="temp", description="d", body="b")
    delete_fact(tmp_path, "temp")
    assert get_fact(tmp_path, "temp") is None
    assert all(e["name"] != "temp" for e in read_index(tmp_path))


def test_list_facts_returns_all(tmp_path):
    write_fact(tmp_path, name="a", description="da", body="ba")
    write_fact(tmp_path, name="b", description="db", body="bb")
    names = {f["name"] for f in list_facts(tmp_path)}
    assert names == {"a", "b"}


def test_type_defaults_and_persists(tmp_path):
    write_fact(tmp_path, name="risk-tolerance", description="moderate", body="...", type="parameter")
    assert get_fact(tmp_path, "risk-tolerance")["type"] == "parameter"
