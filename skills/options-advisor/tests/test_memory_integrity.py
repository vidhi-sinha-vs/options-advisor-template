"""Index-wipe guard + atomic writes (audit 2026-07-29, F-A3 / E1 / E2).

`memory/INDEX.md` is TRACKED and pushed; the fact bodies it indexes are
gitignored. So `_rebuild_index` regenerates a shared artifact from local-only
state, and on any checkout without the bodies — a fresh clone, the owner's
machine, or a LOOP.md build worktree — one ordinary write silently truncated
the index and the Workflow 4 checkpoint pushed the truncation.

Measured before the fix: 56 facts -> 1 on `write_fact`, 56 -> 0 on `delete_fact`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import usermemory


def _seed_index(memory_dir, names):
    """Write an INDEX.md listing `names` with NO corresponding body files."""
    lines = [f"- [{n}]({n}.md) — description for {n}" for n in names]
    (Path(memory_dir) / "INDEX.md").write_text(
        usermemory._INDEX_HEADER + "\n".join(lines) + "\n"
    )


# --- the wipe, refused ------------------------------------------------------

def test_write_fact_refuses_to_orphan_indexed_facts(tmp_path):
    """A bodies-less checkout must fail loudly, not truncate and push."""
    _seed_index(tmp_path, ["alpha", "beta", "gamma"])
    with pytest.raises(ValueError) as e:
        usermemory.write_fact(tmp_path, "delta", "a new fact", "body")
    msg = str(e.value)
    assert "alpha" in msg and "beta" in msg and "gamma" in msg
    # The index must be untouched, not half-written.
    assert "alpha" in (tmp_path / "INDEX.md").read_text()


def test_delete_fact_refuses_when_other_bodies_are_missing(tmp_path):
    _seed_index(tmp_path, ["alpha", "beta"])
    with pytest.raises(ValueError):
        usermemory.delete_fact(tmp_path, "alpha")
    assert "beta" in (tmp_path / "INDEX.md").read_text()


def test_index_survives_the_exact_measured_scenario(tmp_path):
    """56 indexed facts, zero local bodies, one write -> refuse, keep all 56."""
    _seed_index(tmp_path, [f"fact-{i:02d}" for i in range(56)])
    before = (tmp_path / "INDEX.md").read_text()
    with pytest.raises(ValueError):
        usermemory.write_fact(tmp_path, "new-one", "d", "b")
    assert (tmp_path / "INDEX.md").read_text() == before


# --- legitimate operations still work --------------------------------------

def test_normal_write_when_bodies_are_present(tmp_path):
    usermemory.write_fact(tmp_path, "alpha", "first", "body")
    usermemory.write_fact(tmp_path, "beta", "second", "body")
    idx = (tmp_path / "INDEX.md").read_text()
    assert "alpha" in idx and "beta" in idx


def test_delete_removes_only_its_own_entry(tmp_path):
    usermemory.write_fact(tmp_path, "alpha", "first", "body")
    usermemory.write_fact(tmp_path, "beta", "second", "body")
    usermemory.delete_fact(tmp_path, "alpha")
    idx = (tmp_path / "INDEX.md").read_text()
    assert "alpha" not in idx
    assert "beta" in idx


def test_allow_prune_is_the_deliberate_escape_hatch(tmp_path):
    """Real curation can drop entries — but only when asked explicitly."""
    _seed_index(tmp_path, ["alpha", "beta"])
    usermemory.rebuild_index(tmp_path, allow_prune=True)
    assert "alpha" not in (tmp_path / "INDEX.md").read_text()


def test_first_run_empty_memory_dir_is_not_an_error(tmp_path):
    """Lifecycle end: nothing written yet, no index. Must just work."""
    usermemory.write_fact(tmp_path, "alpha", "first", "body")
    assert (tmp_path / "INDEX.md").exists()


# --- atomic writes (E2) ----------------------------------------------------

def test_writes_leave_no_temp_files(tmp_path):
    usermemory.write_fact(tmp_path, "alpha", "first", "body")
    assert list(tmp_path.glob("*.tmp")) == []


def test_index_write_is_atomic_via_replace(tmp_path, monkeypatch):
    """A crash mid-write must not truncate the only tracked copy of memory."""
    usermemory.write_fact(tmp_path, "alpha", "first", "body")
    good = (tmp_path / "INDEX.md").read_text()

    import os
    real_replace = os.replace

    def boom(src, dst):
        raise OSError("simulated crash between write and rename")

    monkeypatch.setattr(usermemory.os, "replace", boom)
    with pytest.raises(OSError):
        usermemory.write_fact(tmp_path, "beta", "second", "body")
    monkeypatch.setattr(usermemory.os, "replace", real_replace)

    # The old index is intact — the partial write went to a temp file.
    assert (tmp_path / "INDEX.md").read_text() == good
