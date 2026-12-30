"""Memory hygiene: description cap, one-time compaction, archive tier
(audit 2026-11-24, F-C6; first reported 2026-08-07 as F-B7).

WHY. `memory/INDEX.md` is "one line per fact, the description is the recall
signal". Measured at the audit it was 374 KB: the median line was 805
characters and one was 18,000, because every update had been APPENDED to the
description as a ` | `-separated history. The index had become the store — and
it is the one memory file that is tracked and pushed, so the history of every
fact was being published. 237 facts were stale past 30 days with nowhere to go.

Three contracts are pinned here:

  1. A description says what the fact IS, in at most `DESCRIPTION_MAX`
     characters. History and detail belong in the (gitignored) body. The cap
     binds on WRITE only — facts already on disk must keep loading.
  2. `compact_descriptions` is the migration, and it is safe by construction:
     dry-run by default, nothing lost (the old description lands verbatim in
     the body), provenance and dates untouched, machine-read bodies still
     parse, and a second run is a no-op.
  3. `archive_fact` gives dated analyses a tier outside the live index without
     ever looking like the fresh-clone "bodies missing" case that
     `rebuild_index` refuses (audit 2026-07-29, F-A3).

All fixtures are synthetic and built in `tmp_path`. Position-count strings are
assembled at run time (see `_COUNT`) because the pre-commit privacy scan judges
every added line of this file and exempts only the gate's own test module.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import pytest

import screener
import usermemory

REPO_ROOT = Path(__file__).resolve().parents[3]

TODAY = "2026-11-24"
GOOD_CSP = "own_worthy: AAPL, MSFT\ncap_usd: 10000\niv_ceiling_pct: 80\n"

# A strike followed by a contract count — the shape the privacy gate refuses.
_COUNT = "330C " + "x" + "3"

HEAD = "Synthetic thesis note on a made-up ticker, kept to one plain sentence."
HISTORY = " | ".join(
    f"2026-0{m}-1{d} update: synthetic follow-up number {m}{d} with more words than it needs"
    for m in range(1, 8) for d in range(3)
)
LONG = f"{HEAD} | {HISTORY}"


def _legacy(memory_dir, name, description, body="body text", **kw):
    """A fact as it sits on disk today: written BEFORE the cap existed.

    `write_fact` (correctly) refuses these now, so the over-long description
    is planted straight into the frontmatter, as the pre-cap writer left it.
    """
    kw.setdefault("today", "2026-07-01")
    usermemory.write_fact(memory_dir, name, "placeholder", body, **kw)
    path = Path(memory_dir) / f"{name}.md"
    path.write_text(path.read_text().replace(
        "description: placeholder", f"description: {description}", 1))
    usermemory.rebuild_index(memory_dir)
    return path


def _frontmatter(path):
    return path.read_text().partition("\n---\n")[0].splitlines()


def _tree(root):
    """Every file under `root` -> its bytes. The exactness oracle."""
    return {str(p.relative_to(root)): p.read_bytes()
            for p in sorted(Path(root).rglob("*")) if p.is_file()}


# --- 1. the description cap --------------------------------------------------

def test_the_cap_is_300_characters():
    assert usermemory.DESCRIPTION_MAX == 300


def test_write_fact_refuses_a_description_over_the_cap(tmp_path):
    with pytest.raises(ValueError) as e:
        usermemory.write_fact(tmp_path, "alpha", "d" * 301, "body")
    assert not (tmp_path / "alpha.md").exists()
    msg = str(e.value)
    # Plain words: what a description is for, and where the rest goes.
    assert "what the fact IS" in msg
    assert "one or two sentences" in msg
    assert "history" in msg and "body" in msg


def test_a_description_exactly_at_the_cap_is_accepted(tmp_path):
    usermemory.write_fact(tmp_path, "alpha", "d" * 300, "body")
    assert len(usermemory.get_fact(tmp_path, "alpha")["description"]) == 300


def test_appending_history_to_a_description_is_what_gets_refused(tmp_path):
    """The exact habit that grew the index: re-write with ` | update` added."""
    usermemory.write_fact(tmp_path, "alpha", HEAD, "body")
    with pytest.raises(ValueError):
        usermemory.write_fact(tmp_path, "alpha", LONG, "body")
    assert usermemory.get_fact(tmp_path, "alpha")["description"] == HEAD


def test_ratify_fact_goes_through_the_same_check(tmp_path):
    """Every writer that puts a description on disk meets the cap — a
    metadata-only rewrite must not be the side door that re-publishes one."""
    path = _legacy(tmp_path, "alpha", LONG, source="inferred")
    before = path.read_bytes()
    with pytest.raises(ValueError, match="one or two sentences"):
        usermemory.ratify_fact(tmp_path, "alpha", ratified="2026-11-24")
    assert path.read_bytes() == before


def test_overlong_fact_already_on_disk_still_loads_and_lists(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    assert usermemory.get_fact(tmp_path, "alpha")["description"] == LONG
    assert [f["name"] for f in usermemory.list_facts(tmp_path)] == ["alpha"]
    assert usermemory.read_index(tmp_path)[0]["description"] == LONG
    usermemory.stale_facts(tmp_path, 30, today=TODAY)
    usermemory.check_consistency(tmp_path)


def test_rebuild_index_does_not_raise_over_another_facts_long_description(tmp_path):
    """The cap binds the fact being WRITTEN, never its untouched neighbours."""
    _legacy(tmp_path, "alpha", LONG)
    usermemory.write_fact(tmp_path, "beta", "a short one", "body")
    usermemory.rebuild_index(tmp_path)
    idx = (tmp_path / "INDEX.md").read_text()
    assert "[alpha]" in idx and "[beta]" in idx


# --- 2. compact_descriptions: the one-time migration -------------------------

def test_dry_run_is_the_default_and_writes_nothing(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    usermemory.write_fact(tmp_path, "beta", "a short one", "body")
    before = _tree(tmp_path)
    report = usermemory.compact_descriptions(tmp_path, today=TODAY)
    assert _tree(tmp_path) == before
    assert set(report) == {"would_change", "skipped", "needs_rewording",
                           "index_bytes_before", "index_bytes_after_estimate"}
    assert report["would_change"] == ["alpha"]
    assert report["skipped"] == [] and report["needs_rewording"] == []


def test_description_becomes_the_text_before_the_first_separator(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert report["changed"] == ["alpha"]
    assert "would_change" not in report
    assert usermemory.get_fact(tmp_path, "alpha")["description"] == HEAD


def test_a_head_that_is_itself_too_long_is_cut_at_a_word_boundary(tmp_path):
    words = " ".join(f"word{i:03d}" for i in range(80))        # no separator at all
    long_head = " ".join(f"lead{i:03d}" for i in range(80)) + " | tail"
    _legacy(tmp_path, "alpha", words)
    _legacy(tmp_path, "beta", long_head)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    for name, original in (("alpha", words), ("beta", long_head)):
        new = usermemory.get_fact(tmp_path, name)["description"]
        assert len(new) <= usermemory.DESCRIPTION_MAX
        assert new.endswith("…")
        stem = new[:-1]
        assert original.startswith(stem)
        assert original[len(stem)] == " ", "cut landed inside a word"


def test_a_cut_prefers_the_end_of_a_sentence_or_clause(tmp_path):
    """Measured on the tracked index at the audit: of 320 descriptions over
    the cap only 141 use the ` | ` separator at all, and only 11 of those have
    a head that fits — so 309 need a cut, and a cut at the 299th character
    leaves 309 lines that stop mid-thought. The last sentence or clause end
    inside the cap is still a word boundary, and it leaves a line that reads
    as a statement. With no such end in reach, the plain word cut applies
    (the test above)."""
    first = "Synthetic thesis on a made-up ticker: own it for the long run."
    second = "Add only on weakness; never above the declared cap"
    tail = " ".join(f"word{i:03d}" for i in range(60))
    for name, desc in (("alpha", f"{first} {second}; {tail}"),
                       ("beta", f"{first} {second}. {tail} | 2026-08-01 update")):
        _legacy(tmp_path, name, desc)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    for name in ("alpha", "beta"):
        assert usermemory.get_fact(tmp_path, name)["description"] == f"{first} {second}…"


def test_a_decimal_point_is_not_a_sentence_end(tmp_path):
    """No sentence ends in reach here, only a price: the plain word cut applies
    and the line is not chopped at "4."."""
    words = " ".join(f"word{i:03d}" for i in range(36))        # 287 characters
    desc = f"{words} at 4.20 or so and then {words}"
    _legacy(tmp_path, "alpha", desc)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    new = usermemory.get_fact(tmp_path, "alpha")["description"]
    assert new == f"{words} at 4.20 or…"


def test_no_ellipsis_when_nothing_had_to_be_cut(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert not usermemory.get_fact(tmp_path, "alpha")["description"].endswith("…")


def test_old_description_is_kept_verbatim_at_the_end_of_the_body(tmp_path):
    _legacy(tmp_path, "alpha", LONG, body="First line of the body.\n\nSecond paragraph.")
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    body = usermemory.get_fact(tmp_path, "alpha")["body"]
    heading = f"## Description history (moved from the index {TODAY})"
    assert body.startswith("First line of the body.\n\nSecond paragraph.")
    assert body.count(heading) == 1
    assert body.endswith(LONG)
    assert body.index(heading) < body.index(LONG)
    assert body.index("Second paragraph.") < body.index(heading)


def test_provenance_and_dates_are_preserved_and_updated_is_not_bumped(tmp_path):
    """A re-filing is not new information: it must not make old content read
    fresh (the staleness-by-touch defeat `ratify_fact` already guards)."""
    path = _legacy(tmp_path, "alpha", HEAD, type="analysis", source="research",
                   today="2026-07-01")
    usermemory.ratify_fact(tmp_path, "alpha", ratified="2026-08-08")
    path.write_text(path.read_text().replace(
        f"description: {HEAD}", f"description: {LONG}", 1))
    before = _frontmatter(path)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    after = _frontmatter(path)
    assert [l for l in after if not l.startswith("description:")] == \
           [l for l in before if not l.startswith("description:")]
    fact = usermemory.get_fact(tmp_path, "alpha")
    assert (fact["type"], fact["source"], fact["ratified"]) == \
           ("analysis", "research", "2026-08-08")
    assert fact["created"] == "2026-07-01" and fact["updated"] == "2026-07-01"


def test_short_facts_are_left_byte_identical(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    usermemory.write_fact(tmp_path, "beta", "short | but with a separator", "body")
    before = (tmp_path / "beta.md").read_bytes()
    report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert report["changed"] == ["alpha"]
    assert (tmp_path / "beta.md").read_bytes() == before


def test_machine_read_fact_keeps_parsing_with_history_as_comment_lines(tmp_path):
    _legacy(tmp_path, "csp-lens-params", LONG, body=GOOD_CSP, source="stated")
    parsed_before = screener.parse_csp_lens_params(
        usermemory.get_fact(tmp_path, "csp-lens-params")["body"])
    report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert report["changed"] == ["csp-lens-params"]
    fact = usermemory.get_fact(tmp_path, "csp-lens-params")
    assert fact["description"] == HEAD
    assert screener.parse_csp_lens_params(fact["body"]) == parsed_before
    usermemory.validate_body("csp-lens-params", fact["body"])
    lines = fact["body"].splitlines()
    assert f"# Description history (moved from the index {TODAY})" in lines
    for old_line in LONG.splitlines():
        assert f"# {old_line}" in lines
    assert lines[-1] == f"# {LONG}"
    # Nothing un-commented was added: every new line is a `#` line.
    added = lines[len(GOOD_CSP.splitlines()):]
    assert all(l.startswith("#") or not l.strip() for l in added)


def test_machine_read_fact_that_would_not_parse_is_skipped_untouched(tmp_path):
    """A body the parser already rejects is not ours to rewrite: leave it,
    say why, and never store a body that fails `validate_body`."""
    path = _legacy(tmp_path, "csp-lens-params", LONG, body=GOOD_CSP, source="stated")
    path.write_text(path.read_text().replace(
        GOOD_CSP, "a prose sentence, not key: value pairs\n"))
    before = path.read_bytes()
    report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert report["changed"] == []
    assert [s["name"] for s in report["skipped"]] == ["csp-lens-params"]
    assert "parser" in report["skipped"][0]["reason"]
    assert path.read_bytes() == before
    assert usermemory.compact_descriptions(tmp_path, today=TODAY)["would_change"] == []


def test_a_shortened_description_the_privacy_gate_refuses_is_not_written(tmp_path):
    """The shortened text is about to be re-published in the tracked index, so
    it meets the gate like any new description. Reported by NAME only — the
    report itself must not become a new copy of the text."""
    leaky = f"Synthetic covered call, the {_COUNT} line | " + HISTORY
    path = _legacy(tmp_path, "alpha", leaky)
    _legacy(tmp_path, "beta", LONG)
    before = path.read_bytes()
    for dry in (True, False):
        report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=dry)
        assert report["needs_rewording"] == ["alpha"]
        assert "alpha" not in report.get("would_change", []) + report.get("changed", [])
        assert _COUNT not in repr(report) and "Synthetic covered call" not in repr(report)
    assert path.read_bytes() == before
    assert usermemory.get_fact(tmp_path, "beta")["description"] == HEAD


def test_compaction_is_idempotent(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    _legacy(tmp_path, "csp-lens-params", LONG, body=GOOD_CSP, source="stated")
    first = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert sorted(first["changed"]) == ["alpha", "csp-lens-params"]
    after_first = _tree(tmp_path)
    second = usermemory.compact_descriptions(tmp_path, today="2026-12-01", dry_run=False)
    assert second["changed"] == []
    assert _tree(tmp_path) == after_first


def test_no_information_is_lost(tmp_path):
    """For EVERY changed fact the old description survives verbatim in the
    new body (as `# ` comment lines when the body is machine-read)."""
    originals = {
        "alpha": LONG,
        "beta-2026-07": " ".join(f"word{i:03d}" for i in range(90)),
        "gamma": HEAD + " | " + "see [[alpha]] and [[research/2026-07-01-x.md]] | " + HISTORY,
        "csp-lens-params": LONG,
    }
    for name, desc in originals.items():
        _legacy(tmp_path, name, desc,
                body=GOOD_CSP if name == "csp-lens-params" else f"body of {name}",
                source="stated")
    report = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert sorted(report["changed"]) == sorted(originals)
    for name in report["changed"]:
        body = usermemory.get_fact(tmp_path, name)["body"]
        if name in usermemory._BODY_PARSERS:
            for line in originals[name].splitlines():
                assert f"# {line}" in body.splitlines()
        else:
            assert originals[name] in body


def test_index_byte_counts_are_honest(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    _legacy(tmp_path, "beta", LONG + " | and more")
    usermemory.write_fact(tmp_path, "gamma", "a short one", "body", source="inferred")
    size = lambda: len((tmp_path / "INDEX.md").read_bytes())
    start = size()
    dry = usermemory.compact_descriptions(tmp_path, today=TODAY)
    assert dry["index_bytes_before"] == start
    assert dry["index_bytes_after_estimate"] < start
    real = usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert real["index_bytes_before"] == start
    # The dry-run estimate is the size the real run actually produces.
    assert size() == dry["index_bytes_after_estimate"] == real["index_bytes_after_estimate"]


def test_compaction_refuses_a_checkout_without_the_bodies(tmp_path):
    """Fresh clone / build worktree: the index lists facts whose bodies are
    not here. Compacting what happens to be local would rebuild — and
    truncate — the tracked index (audit 2026-07-29, F-A3)."""
    _legacy(tmp_path, "alpha", LONG)
    idx = tmp_path / "INDEX.md"
    idx.write_text(idx.read_text() + "- [elsewhere](elsewhere.md) — body lives on the other machine\n")
    before = _tree(tmp_path)
    for dry in (True, False):
        with pytest.raises(ValueError, match="elsewhere"):
            usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=dry)
    assert _tree(tmp_path) == before


def test_compaction_leaves_no_temp_files(tmp_path):
    _legacy(tmp_path, "alpha", LONG)
    usermemory.compact_descriptions(tmp_path, today=TODAY, dry_run=False)
    assert list(tmp_path.rglob("*.tmp")) == []


# --- 4. the archive tier -----------------------------------------------------

def _analysis(memory_dir, name, body="dated analysis body", today="2026-07-01", **kw):
    kw.setdefault("type", "analysis")
    return usermemory.write_fact(memory_dir, name, f"analysis note {name}", body,
                                 today=today, **kw)


def test_candidates_are_old_dated_analyses(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")                       # month-dated
    _analysis(tmp_path, "amd-print-2026-07-15", today="2026-07-15")  # day-dated
    got = usermemory.archive_candidates(tmp_path, today=TODAY)
    assert got == [
        {"name": "amd-print-2026-07-15", "age_days": 132, "type": "analysis"},
        {"name": "nvda-read-2026-07", "age_days": 146, "type": "analysis"},
    ]


def test_candidates_never_carry_the_description(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    for row in usermemory.archive_candidates(tmp_path, today=TODAY):
        assert set(row) == {"name", "age_days", "type"}


def test_undated_names_and_young_facts_are_not_candidates(tmp_path):
    _analysis(tmp_path, "risk-notes")                              # no date in the name
    _analysis(tmp_path, "2026-07-first-look")                      # date is not the suffix
    _analysis(tmp_path, "nvda-read-2026-11", today="2026-11-01")   # 23 days old
    _analysis(tmp_path, "edge-2026-09", today="2026-09-25")        # exactly 60 days
    assert usermemory.archive_candidates(tmp_path, today=TODAY) == []
    assert [r["name"] for r in
            usermemory.archive_candidates(tmp_path, min_age_days=59, today=TODAY)] == ["edge-2026-09"]


def test_age_falls_back_to_created_when_updated_is_absent(tmp_path):
    path = _analysis(tmp_path, "nvda-read-2026-07")
    path.write_text("\n".join(l for l in path.read_text().split("\n")
                              if not l.startswith("updated:")))
    assert usermemory.get_fact(tmp_path, "nvda-read-2026-07")["updated"] is None
    assert [r["age_days"] for r in usermemory.archive_candidates(tmp_path, today=TODAY)] == [146]


def test_a_fact_with_no_date_stamp_at_all_is_never_a_candidate(tmp_path):
    """Age that cannot be computed is not assumed old."""
    path = _analysis(tmp_path, "nvda-read-2026-07")
    path.write_text("\n".join(l for l in path.read_text().split("\n")
                              if not l.startswith(("updated:", "created:"))))
    assert usermemory.archive_candidates(tmp_path, today=TODAY) == []


def test_parameters_rules_and_machine_read_facts_are_never_candidates(tmp_path, monkeypatch):
    _analysis(tmp_path, "cap-2026-07", type="parameter")
    _analysis(tmp_path, "rule-2026-07", type="rule")
    _analysis(tmp_path, "lens-2026-07")
    _analysis(tmp_path, "nvda-read-2026-07")
    monkeypatch.setitem(usermemory._BODY_PARSERS, "lens-2026-07",
                        ("screener", "parse_universe"))
    assert [r["name"] for r in usermemory.archive_candidates(tmp_path, today=TODAY)] == \
           ["nvda-read-2026-07"]


def test_a_fact_a_live_fact_links_to_is_not_a_candidate(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    _analysis(tmp_path, "amd-read-2026-07")
    usermemory.write_fact(tmp_path, "semis-sizing", "how she sizes semis",
                          "Derived in [[nvda-read-2026-07]].", today="2026-07-01")
    assert [r["name"] for r in usermemory.archive_candidates(tmp_path, today=TODAY)] == \
           ["amd-read-2026-07"]


def test_links_between_candidates_do_not_protect_each_other(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07", body="Follows [[amd-read-2026-07]].")
    _analysis(tmp_path, "amd-read-2026-07", body="Follows [[nvda-read-2026-07]].")
    assert [r["name"] for r in usermemory.archive_candidates(tmp_path, today=TODAY)] == \
           ["amd-read-2026-07", "nvda-read-2026-07"]


def test_protection_follows_the_chain_from_a_live_fact(tmp_path):
    """live -> A -> B: A stays (a live fact cites it), so A is itself live,
    so B stays too. Archiving B would leave A citing an archived fact."""
    _analysis(tmp_path, "b-read-2026-07")
    _analysis(tmp_path, "a-read-2026-07", body="Built on [[b-read-2026-07]].")
    _analysis(tmp_path, "c-read-2026-07")
    usermemory.write_fact(tmp_path, "semis-sizing", "how she sizes semis",
                          "See [[a-read-2026-07]].", today="2026-07-01")
    assert [r["name"] for r in usermemory.archive_candidates(tmp_path, today=TODAY)] == \
           ["c-read-2026-07"]


def test_archive_moves_the_body_unchanged_and_drops_it_from_the_live_index(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07", source="research")
    _analysis(tmp_path, "keep-me-2026-07")
    body_bytes = (tmp_path / "nvda-read-2026-07.md").read_bytes()
    index_line = next(l for l in (tmp_path / "INDEX.md").read_text().splitlines()
                      if l.startswith("- [nvda-read-2026-07]"))

    dest = usermemory.archive_fact(tmp_path, "nvda-read-2026-07")

    assert Path(dest) == tmp_path / "archive" / "nvda-read-2026-07.md"
    assert not (tmp_path / "nvda-read-2026-07.md").exists()
    assert Path(dest).read_bytes() == body_bytes
    live = (tmp_path / "INDEX.md").read_text()
    assert "nvda-read-2026-07" not in live and "[keep-me-2026-07]" in live
    # Same line format as the live index, one line per archived fact.
    archived = (tmp_path / "archive" / "INDEX.md").read_text().splitlines()
    assert archived.count(index_line) == 1
    assert "_[research]_" in index_line


def test_archive_index_gains_one_line_per_archived_fact(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    _analysis(tmp_path, "amd-read-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    usermemory.archive_fact(tmp_path, "amd-read-2026-07")
    lines = [l for l in (tmp_path / "archive" / "INDEX.md").read_text().splitlines()
             if l.startswith("- [")]
    assert [l.split("]")[0] for l in lines] == ["- [nvda-read-2026-07", "- [amd-read-2026-07"]


def test_get_fact_still_finds_an_archived_fact(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07", body="the analysis")
    _analysis(tmp_path, "keep-me-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    fact = usermemory.get_fact(tmp_path, "nvda-read-2026-07")
    assert fact["archived"] is True
    assert fact["body"] == "the analysis" and fact["type"] == "analysis"
    assert not usermemory.get_fact(tmp_path, "keep-me-2026-07").get("archived")
    assert usermemory.get_fact(tmp_path, "never-existed") is None


def test_list_facts_excludes_archived_unless_asked(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    _analysis(tmp_path, "keep-me-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    assert [f["name"] for f in usermemory.list_facts(tmp_path)] == ["keep-me-2026-07"]
    everything = usermemory.list_facts(tmp_path, include_archived=True)
    assert sorted(f["name"] for f in everything) == ["keep-me-2026-07", "nvda-read-2026-07"]
    assert {f["name"]: bool(f.get("archived")) for f in everything} == \
           {"keep-me-2026-07": False, "nvda-read-2026-07": True}
    # The archive's own index is never mistaken for a fact.
    assert "INDEX" not in {f["name"] for f in everything}


def test_archived_facts_leave_the_stale_and_unratified_queues(tmp_path):
    """The point of the tier: 237 stale facts had nowhere to go."""
    _analysis(tmp_path, "nvda-read-2026-07", source="inferred")
    assert len(usermemory.stale_facts(tmp_path, 30, today=TODAY)) == 1
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    assert usermemory.stale_facts(tmp_path, 30, today=TODAY) == []
    assert usermemory.unratified_facts(tmp_path) == []


def test_a_link_to_an_archived_fact_is_not_dangling(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    usermemory.write_fact(tmp_path, "semis-sizing", "how she sizes semis",
                          "Derived in [[nvda-read-2026-07]]; also [[gone-entirely]].",
                          source="stated", today=TODAY)
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    issues = usermemory.check_consistency(tmp_path)
    dangling = [i["target"] for i in issues if i["kind"] == "dangling_link"]
    assert dangling == ["gone-entirely"]
    assert [i for i in issues if i["kind"] == "index_orphan"] == []


def test_unarchive_reverses_archive_exactly(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07", source="research")
    _analysis(tmp_path, "keep-me-2026-07")
    before = _tree(tmp_path)
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    assert _tree(tmp_path) != before
    restored = usermemory.unarchive_fact(tmp_path, "nvda-read-2026-07")
    assert Path(restored) == tmp_path / "nvda-read-2026-07.md"
    assert _tree(tmp_path) == before
    assert not (tmp_path / "archive").exists()
    assert not usermemory.get_fact(tmp_path, "nvda-read-2026-07").get("archived")


def test_unarchive_one_of_two_leaves_the_other_archived(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    _analysis(tmp_path, "amd-read-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    after_one = _tree(tmp_path)
    usermemory.archive_fact(tmp_path, "amd-read-2026-07")
    usermemory.unarchive_fact(tmp_path, "amd-read-2026-07")
    assert _tree(tmp_path) == after_one
    assert usermemory.get_fact(tmp_path, "nvda-read-2026-07")["archived"] is True


def test_archive_refuses_parameter_rule_and_machine_read_facts(tmp_path):
    _analysis(tmp_path, "cap-2026-07", type="parameter")
    _analysis(tmp_path, "rule-2026-07", type="rule")
    usermemory.write_fact(tmp_path, "csp-lens-params", "lens inputs", GOOD_CSP,
                          type="analysis", source="stated", today="2026-07-01")
    before = _tree(tmp_path)
    for name in ("cap-2026-07", "rule-2026-07", "csp-lens-params"):
        with pytest.raises(ValueError):
            usermemory.archive_fact(tmp_path, name)
    with pytest.raises(ValueError):
        usermemory.archive_fact(tmp_path, "never-existed")
    assert _tree(tmp_path) == before


def test_unarchive_refuses_what_is_not_archived(tmp_path):
    _analysis(tmp_path, "nvda-read-2026-07")
    with pytest.raises(ValueError):
        usermemory.unarchive_fact(tmp_path, "nvda-read-2026-07")


def test_an_archived_name_cannot_be_silently_rewritten_as_a_second_copy(tmp_path):
    """`get_fact` now answers for archived names, so a writer that reads then
    writes would mint a live twin beside the archived body. Refuse, and say
    which call undoes the archive."""
    _analysis(tmp_path, "nvda-read-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    with pytest.raises(ValueError, match="unarchive_fact"):
        _analysis(tmp_path, "nvda-read-2026-07", body="a second copy")
    with pytest.raises(ValueError, match="unarchive_fact"):
        usermemory.ratify_fact(tmp_path, "nvda-read-2026-07", ratified=TODAY)
    assert not (tmp_path / "nvda-read-2026-07.md").exists()


def test_gitignore_keeps_the_archive_out_of_git():
    """`/memory/*.md` does not reach a subdirectory, so without its own line
    every archived body — and archive/INDEX.md — would be stageable."""
    lines = [l.strip() for l in (REPO_ROOT / ".gitignore").read_text().splitlines()]
    assert "/memory/archive/" in lines


# --- 4b. the archive and the fresh-clone guard do not confuse each other -----

def test_archiving_does_not_look_like_bodies_missing(tmp_path):
    """After an archive the next ordinary write must just work, and must not
    resurrect the archived fact in the live index."""
    _analysis(tmp_path, "nvda-read-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    usermemory.write_fact(tmp_path, "beta", "second", "body")
    usermemory.rebuild_index(tmp_path)
    idx = (tmp_path / "INDEX.md").read_text()
    assert "[beta]" in idx and "nvda-read-2026-07" not in idx


def test_an_interrupted_archive_is_not_reported_as_a_missing_body(tmp_path):
    """Crash between the move and the index rebuild: the body is in archive/,
    the live index still lists it. That is an archive in progress, not a
    fresh clone — the next write finishes the job instead of refusing."""
    _analysis(tmp_path, "nvda-read-2026-07")
    (tmp_path / "archive").mkdir()
    (tmp_path / "nvda-read-2026-07.md").rename(tmp_path / "archive" / "nvda-read-2026-07.md")
    assert "nvda-read-2026-07" in (tmp_path / "INDEX.md").read_text()
    usermemory.write_fact(tmp_path, "beta", "second", "body")
    assert "nvda-read-2026-07" not in (tmp_path / "INDEX.md").read_text()


def test_fresh_clone_guard_still_refuses_with_an_archive_present(tmp_path):
    """The guard must not be loosened by the tier: an indexed fact whose body
    is in NEITHER place is still the F-A3 wipe, and still refused."""
    _analysis(tmp_path, "nvda-read-2026-07")
    _analysis(tmp_path, "amd-read-2026-07")
    usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    idx = tmp_path / "INDEX.md"
    idx.write_text(idx.read_text() + "- [elsewhere](elsewhere.md) — body lives on the other machine\n")
    kept = idx.read_text()
    with pytest.raises(ValueError, match="elsewhere"):
        usermemory.write_fact(tmp_path, "beta", "second", "body")
    with pytest.raises(ValueError, match="elsewhere"):
        usermemory.rebuild_index(tmp_path)
    assert idx.read_text() == kept


def test_archive_on_a_checkout_without_the_bodies_moves_nothing(tmp_path):
    """Refuse BEFORE the move — a refusal that leaves the body half-filed
    would be a new way to lose it."""
    _analysis(tmp_path, "nvda-read-2026-07")
    idx = tmp_path / "INDEX.md"
    idx.write_text(idx.read_text() + "- [elsewhere](elsewhere.md) — body lives on the other machine\n")
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="elsewhere"):
        usermemory.archive_fact(tmp_path, "nvda-read-2026-07")
    assert _tree(tmp_path) == before
