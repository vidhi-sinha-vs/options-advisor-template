"""Self-updating user-parameter memory.

One fact per file under <memory_dir>/<name>.md with simple YAML-ish frontmatter
(name, description, type) plus a free-text body, and an always-loaded INDEX.md
listing every fact. Mirrors the DIY 'dreaming' memory pattern from
reference/cowork-deep-research.md: the description is the recall signal.

NOTE (audit 2026-07-29, F-A8): INDEX.md was designed as a "cheap always-loaded
index" and is neither — it is ~29KB, larger than SKILL.md, and nothing loads it
automatically (only SKILL.md's Workflow 2 asks). Descriptions have become the
store. Keep them SHORT and qualitative; figures belong in the body.

That note was prose, and prose did not hold: by 2026-11-24 the index was 374KB
(audit F-C6). Three mechanisms replace it:

  DESCRIPTION_MAX        a description over the cap is refused at write
  compact_descriptions   the one-time migration that moves description
                         history into the bodies, dry-run by default
  archive_fact           a tier for old dated analyses, outside the live
                         index and outside git (`memory/archive/`)

Named `usermemory` (not `memory`) to avoid shadowing the memory/ directory.
"""
import os
import re
from datetime import date
from pathlib import Path

import privacy

_INDEX = "INDEX.md"

# A description is one index line and "the recall signal". Every update used to
# be APPENDED to it as a ` | `-separated history, so the median line reached
# 805 characters and one reached 18,000 — the index became the store, and it is
# the one memory file that is tracked and pushed (audit 2026-11-24, F-C6).
# The cap binds on WRITE only: facts already on disk keep loading, and
# `compact_descriptions` is how they come under it.
DESCRIPTION_MAX = 300
_HISTORY_SEP = " | "
_HISTORY_HEADING = "Description history (moved from the index {today})"

# Archive tier (F-C6): 237 facts were stale past 30 days with nowhere to go.
# A subdirectory, so the live `*.md` glob never sees it; gitignored by its own
# line, because `/memory/*.md` does not reach a subdirectory.
_ARCHIVE = "archive"
_ARCHIVE_HEADER = ("# Archived Memory Index\n\nFacts moved out of the live index by "
                   "`usermemory.archive_fact`. Local only — this directory is gitignored.\n\n")
_NEVER_ARCHIVED_TYPES = ("parameter", "rule")
_DATED_NAME = re.compile(r"-\d{4}-\d{2}(?:-\d{2})?$")
_LINK = re.compile(r"\[\[([^\]]+)\]\]")

# Provenance. Nothing structurally separated a parameter the user STATED from one
# the agent INFERRED, so a fabricated price trigger carried her authority
# and overrode a passing covered-call gate; the only detector was her denying it
# (audit 2026-07-29, F-A2 — second such incident in seven days).
#
# "unattributed" is the default on purpose: an agent that does not say must not
# be read as quoting her. Anything not "stated" needs ratification.
_SOURCES = ("stated", "inferred", "research", "unattributed")
_INDEX_HEADER = "# User Memory Index\n\nOne line per learned fact. The description is the recall signal.\n\n"

# Machine-parsed fact bodies (audit 2026-08-07, F-B5). These facts are parser
# INPUTS: a malformed body was accepted silently and only failed at the next
# scan — three silent lens outages, each protected only by
# prose in the fact's own description. So the parser runs AT WRITE TIME and a
# body it rejects is never stored. Lazy imports: screener/bookrisk import this
# module inside functions, so a top-level import here would be circular.
_BODY_PARSERS = {
    "csp-lens-params": ("screener", "parse_csp_lens_params"),
    "technical-lens-params": ("screener", "parse_technical_lens_params"),
    "earnings-calendar": ("screener", "parse_earnings_calendar"),
    "recovery-watch": ("screener", "parse_recovery_watch"),
    "price-levels": ("screener", "parse_price_levels"),
    "watch-universe": ("screener", "parse_universe"),
    "book-risk-params": ("bookrisk", "parse_book_risk_params"),
    "account-approvals": ("screener", "parse_account_approvals"),
    "dated-plans": ("screener", "parse_dated_plans"),
    "spread-lens-params": ("screener", "parse_spread_lens_params"),
    "share-campaigns": ("screener", "parse_share_campaigns"),
    # Standing assignment answers, one `<broker> <TICKER>: yes|no` per line, read
    # by advise.build_candidate so a ruling she already gave is assumed and
    # stated, not asked again (audit 2026-11-24, F-C5).
    "assignment-rulings": ("advise", "parse_assignment_rulings"),
}


def validate_body(name, body):
    """Run the registered parser over a machine-read fact's body; raise on failure.

    No-op for facts without a registered parser. Never guesses: the raised
    error names the slug and carries the parser's own line-level message, so
    the fix is to the write, not a silent store-then-outage.
    """
    entry = _BODY_PARSERS.get(name)
    if entry is None:
        return
    import importlib
    mod, fn = entry
    parser = getattr(importlib.import_module(mod), fn)
    try:
        parser(body)
    except ValueError as e:
        raise ValueError(
            f"fact {name!r} body failed its parser ({mod}.{fn}): {e}. "
            "This fact is machine-read at scan time — a body stored malformed "
            "is a silent lens outage. "
            "Fix the body; `#` comment lines are legal in every fact parser."
        ) from e


def _atomic_write(path, content):
    """Write via a temp file + os.replace so a crash cannot truncate `path`.

    memory/INDEX.md is the only tracked copy of the memory index; a partial
    write there loses it (audit 2026-07-29, edge case E2).
    """
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(content)
    try:
        os.replace(tmp, path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _fact_path(memory_dir, name):
    return Path(memory_dir) / f"{name}.md"


def _archive_dir(memory_dir):
    return Path(memory_dir) / _ARCHIVE


def _archive_path(memory_dir, name):
    return _archive_dir(memory_dir) / f"{name}.md"


def _archived_names(memory_dir):
    d = _archive_dir(memory_dir)
    if not d.is_dir():
        return set()
    return {p.stem for p in d.glob("*.md") if p.name != _INDEX}


def _check_description(name, description):
    """The cap every writer of a description goes through. Raises ValueError."""
    n = len(description or "")
    if n > DESCRIPTION_MAX:
        raise ValueError(
            f"fact {name!r}: the description is {n} characters and the limit is "
            f"{DESCRIPTION_MAX}. A description states what the fact IS, in one or "
            "two sentences — it is one line of the index, and the index is "
            "tracked and pushed. The fact's history, its updates and its detail "
            "belong in the body. "
            "Do not append ` | <update>` to a description: put the update in the "
            "body and leave the description alone. For a fact already over the "
            "limit on disk, run usermemory.compact_descriptions(memory_dir) "
            "(dry run first)."
        )


def _refuse_if_archived(memory_dir, name):
    """`get_fact` answers for archived names, so a read-then-write would mint a
    live twin beside the archived body. Refuse instead."""
    if not _fact_path(memory_dir, name).exists() and _archive_path(memory_dir, name).exists():
        raise ValueError(
            f"fact {name!r} is archived ({_ARCHIVE}/{name}.md). Writing it now "
            "would create a second, live copy. Call "
            "usermemory.unarchive_fact(memory_dir, name) first, or pick a new name."
        )


def write_fact(memory_dir, name, description, body, type="parameter",
               source="unattributed", today=None):
    """Write or update one fact.

    `source` records PROVENANCE and is not cosmetic — see _SOURCES. Pass
    "stated" only for something the user actually said; "inferred" for anything the
    agent concluded, which then shows up in the index and in
    `unratified_facts()` until she confirms it.

    `description` says what the fact IS, in at most DESCRIPTION_MAX characters.
    It is not a changelog: an update goes in `body`.
    """
    if source not in _SOURCES:
        raise ValueError(
            f"unknown source {source!r}; use one of {', '.join(_SOURCES)}. "
            "Provenance is required: an inferred parameter must never be "
            "indistinguishable from one she stated (audit F-A2)."
        )
    _check_description(name, description)
    _refuse_if_archived(memory_dir, name)
    # INDEX.md is TRACKED and auto-pushed while bodies are gitignored, so the
    # description is a synced channel and the body is not. Gate the description
    # only (audit 2026-07-29 F-A1: five leaks landed here in three days).
    privacy.assert_clean(description, "description", f"fact {name!r}")
    # Machine-read bodies must parse at write time, not fail at the next scan
    # (audit 2026-08-07, F-B5 — third silent lens outage).
    validate_body(name, body)
    Path(memory_dir).mkdir(parents=True, exist_ok=True)

    stamp = str(today or date.today().isoformat())
    existing = get_fact(memory_dir, name)
    created = (existing or {}).get("created") or stamp

    content = (
        f"---\nname: {name}\ndescription: {description}\ntype: {type}\n"
        f"source: {source}\ncreated: {created}\nupdated: {stamp}\n---\n\n{body}\n"
    )
    path = _fact_path(memory_dir, name)
    _atomic_write(path, content)
    rebuild_index(memory_dir)
    return path


def _parse(path):
    text = path.read_text()
    fm, _, body = text.partition("\n---\n")
    meta = {}
    for line in fm.splitlines():
        if ":" in line and not line.startswith("---"):
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip()
    src = meta.get("source", "unattributed")
    return {
        "name": meta.get("name", path.stem),
        "description": meta.get("description", ""),
        "type": meta.get("type", "parameter"),
        # Facts written before 2026-07-29 have no provenance stamp. They read as
        # "unattributed" rather than "stated" — absent provenance is a fact about
        # the fact, not a licence to treat it as her word.
        "source": src if src in _SOURCES else "unattributed",
        "ratified": meta.get("ratified") or None,
        "created": meta.get("created") or None,
        "updated": meta.get("updated") or None,
        "body": body.strip(),
    }


def get_fact(memory_dir, name):
    """One fact by name, or None. An archived fact is still found, and says so
    with `archived: True` — archiving files a fact away, it does not forget it."""
    path = _fact_path(memory_dir, name)
    if path.exists():
        return _parse(path)
    archived = _archive_path(memory_dir, name)
    if archived.exists():
        return {**_parse(archived), "archived": True}
    return None


def list_facts(memory_dir, include_archived=False):
    """Live facts, sorted by name. `include_archived=True` appends the archive
    tier (each marked `archived: True`); every queue built on this function —
    the index, staleness, ratification, consistency — sees live facts only."""
    d = Path(memory_dir)
    if not d.exists():
        return []
    facts = [_parse(p) for p in sorted(d.glob("*.md")) if p.name != _INDEX]
    if include_archived and _archive_dir(memory_dir).is_dir():
        facts += [{**_parse(p), "archived": True}
                  for p in sorted(_archive_dir(memory_dir).glob("*.md"))
                  if p.name != _INDEX]
    return facts


def delete_fact(memory_dir, name):
    path = _fact_path(memory_dir, name)
    if path.exists():
        path.unlink()
    # `removing=` exempts exactly this fact from the orphan check, so a real
    # delete works while a bodies-less checkout still refuses.
    rebuild_index(memory_dir, removing=name)


def read_index(memory_dir):
    """Return the index as structured rows (parsed from the fact files)."""
    return [{"name": f["name"], "description": f["description"]} for f in list_facts(memory_dir)]


def _indexed_names(memory_dir):
    """Names currently listed in INDEX.md, whether or not their bodies exist."""
    p = Path(memory_dir) / _INDEX
    if not p.exists():
        return set()
    return set(re.findall(r"^- \[([^\]]+)\]", p.read_text(), re.M))


def rebuild_index(memory_dir, *, removing=None, allow_prune=False):
    """Regenerate INDEX.md from the local fact bodies.

    INDEX.md is TRACKED and pushed; the bodies are gitignored. So this function
    writes a SHARED artifact from LOCAL-ONLY state, and on a checkout that lacks
    the bodies — a fresh clone, a second machine, a LOOP.md build worktree —
    a naive regeneration silently deletes every entry whose body isn't here, and
    the Workflow 4 checkpoint pushes the deletion (audit 2026-07-29, F-A3;
    measured 56 facts -> 1).

    So it refuses: if the existing index lists facts with no local body, raise
    and change nothing. `removing` exempts the one fact a `delete_fact` meant to
    drop. `allow_prune=True` is the deliberate escape hatch for real curation.

    An ARCHIVED fact is not a missing body: its body is local, in `archive/`,
    and it was moved there on purpose. Only a fact whose body is in neither
    place is the fresh-clone case.
    """
    facts = list_facts(memory_dir)
    orphaned = _orphaned(memory_dir, facts, removing)

    if orphaned and not allow_prune:
        shown = ", ".join(orphaned[:8]) + (" …" if len(orphaned) > 8 else "")
        raise ValueError(
            f"refusing to rebuild {_INDEX}: {len(orphaned)} indexed fact(s) have no "
            f"local body and would be silently deleted from a TRACKED, pushed file "
            f"({shown}).\n"
            "This is the fresh-clone / second-machine / build-worktree case. Restore "
            "the bodies first (reference/CLAUDE-CODE-SETUP.md), or pass "
            "allow_prune=True if you really mean to drop them."
        )

    _atomic_write(Path(memory_dir) / _INDEX, _render_index(facts))


def _orphaned(memory_dir, facts=None, removing=None):
    """Indexed names whose body is neither live nor archived (see rebuild_index)."""
    facts = list_facts(memory_dir) if facts is None else facts
    local = {f["name"] for f in facts}
    expected_gone = {removing} if removing else set()
    return sorted(_indexed_names(memory_dir) - local
                  - _archived_names(memory_dir) - expected_gone)


def _refuse_without_bodies(memory_dir, doing, removing=None):
    """Raise BEFORE a multi-step operation touches anything, when its closing
    `rebuild_index` would refuse — a refusal after the first write or move
    would leave the work half-done."""
    orphaned = _orphaned(memory_dir, removing=removing)
    if orphaned:
        shown = ", ".join(orphaned[:8]) + (" …" if len(orphaned) > 8 else "")
        raise ValueError(
            f"refusing to {doing}: {len(orphaned)} indexed fact(s) have no local "
            f"body ({shown}). This is the fresh-clone / second-machine / "
            "build-worktree case — run it on the machine that holds the bodies. "
            "Nothing was changed."
        )


def _index_line(fact):
    # Mark only what the agent authored. Every pre-2026-07-29 fact is
    # "unattributed", so tagging those would tag all 56 and the marker would mean
    # nothing — they surface through `unratified_facts()` instead, which is a
    # curation queue rather than index noise. "inferred" and "research" are the
    # cases that can quietly acquire her authority, so those are visible inline.
    src = fact.get("source", "unattributed")
    tag = f" _[{src}]_" if src in ("inferred", "research") else ""
    return f"- [{fact['name']}]({fact['name']}.md){tag} — {fact['description']}"


def _render_index(facts):
    lines = [_index_line(f) for f in facts]
    return _INDEX_HEADER + "\n".join(lines) + ("\n" if lines else "")


# Kept for callers that predate the public name.
_rebuild_index = rebuild_index


def unratified_facts(memory_dir):
    """Facts awaiting the user's confirmation — not `source: stated` and not
    carrying a `ratified:` stamp.

    Surface these for ratification rather than letting an inferred parameter
    quietly acquire her authority (audit F-A2). `ratified` exists because
    provenance and sign-off are different facts (2026-08-08 drain): a research
    verdict can never honestly become "stated" — it is evidence, not her word —
    but she can still sign off on keeping it. Flipping `source` would erase
    where the fact came from; the stamp records her yes WITHOUT laundering
    provenance.
    """
    return [f for f in list_facts(memory_dir)
            if f.get("source") != "stated" and not f.get("ratified")]


def ratify_fact(memory_dir, name, *, source=None, ratified=None, created=None,
                today=None):
    """Metadata-only update: correct provenance and/or record her sign-off.

    The drain entry point the queue never had (audit 2026-08-07, F-B7: the
    only exit was an agent rewriting `source="stated"` on its own authority via
    a full write_fact). Contract:
      - description and body are preserved BYTE-IDENTICAL — this can never be
        used to edit content;
      - `updated:` is NOT touched (a metadata stamp must not make weeks-old
        content read fresh — the staleness-by-touch defeat); if absent it is
        set to `created` so staleness becomes computable but honestly old;
      - `source="stated"` still means SHE SAID IT — pass it only when the
        fact's own record carries her words/approval; use `ratified=` for her
        sign-off on inferred/research facts;
      - `created=` backfills a missing birthdate only; an existing one is
        never overwritten (rewrites were minting false birthdates).
    """
    fact = get_fact(memory_dir, name)
    if fact is None:
        raise ValueError(f"no fact named {name!r} in {memory_dir}")
    _refuse_if_archived(memory_dir, name)
    if source is not None and source not in _SOURCES:
        raise ValueError(f"unknown source {source!r}; use one of {', '.join(_SOURCES)}")
    # This rewrites the file, description included, and can change the fact's
    # index line (the provenance tag) — so the description meets the same cap
    # as in write_fact. A fact still over it is compacted first, not ratified
    # around (audit 2026-11-24, F-C6).
    _check_description(name, fact["description"])
    stamp = str(today or date.today().isoformat())
    new_source = source or fact.get("source", "unattributed")
    new_created = fact.get("created") or created or None
    new_updated = fact.get("updated") or new_created or stamp
    new_ratified = fact.get("ratified") or (str(ratified) if ratified else None)
    lines = [f"name: {name}", f"description: {fact['description']}",
             f"type: {fact['type']}", f"source: {new_source}"]
    if new_ratified:
        lines.append(f"ratified: {new_ratified}")
    if new_created:
        lines.append(f"created: {new_created}")
    lines.append(f"updated: {new_updated}")
    content = "---\n" + "\n".join(lines) + f"\n---\n\n{fact['body']}\n"
    _atomic_write(_fact_path(memory_dir, name), content)
    rebuild_index(memory_dir)
    return get_fact(memory_dir, name)


def stale_facts(memory_dir, max_age_days=30, today=None):
    """Facts not updated within `max_age_days`, plus every undated fact.

    Before 2026-07-29 there was no timestamp at all, so staleness could not be
    computed and "periodic curation" (SKILL.md Workflow 3) had no trigger and no
    stamp (audit F-A12). An undated fact is reported with age_days=None — it
    surfaces rather than being assumed fresh.
    """
    ref = date.fromisoformat(today) if isinstance(today, str) else (today or date.today())
    out = []
    for f in list_facts(memory_dir):
        age = None
        if f.get("updated"):
            try:
                age = (ref - date.fromisoformat(f["updated"])).days
            except ValueError:
                age = None
        if age is None or age > max_age_days:
            out.append({**f, "age_days": age})
    return out


def check_consistency(memory_dir):
    """Structural problems a curation pass should fix. Warn-only, never raises.

    Each check exists because the 2026-07-29 audit found a live instance that
    nothing in the engine or the test suite could detect (F-A12):
      dangling [[link]]   — `risk-level-framework` cited a fact renamed 2026-07-15
      near-homonym slugs  — `book-risk-params` vs `book-risk-parameters`, which
                            cross-cited each other as authoritative
      index drift         — an INDEX.md entry whose body is gone (see rebuild_index)
      undated facts       — no timestamp, so staleness is uncomputable
      unattributed facts  — provenance absent, so inferred reads as stated (F-A2)
    """
    facts = list_facts(memory_dir)
    names = {f["name"] for f in facts}
    # An archived fact was filed away, not renamed or deleted: a link to it
    # still resolves (`get_fact` finds it), so it is not dangling.
    linkable = names | _archived_names(memory_dir)
    out = []

    for f in facts:
        for tgt in sorted(set(_LINK.findall(f["body"] + f["description"]))):
            if "/" in tgt or tgt.endswith(".md"):
                # Cross-store link (e.g. [[research/2026-08-04-x.md]]) — check
                # the FILE, not the fact list. Half the checker's dangling
                # output was this false positive (audit 2026-08-07, F-B7).
                p = Path(memory_dir).parent / tgt
                if not p.exists():
                    out.append({"kind": "dangling_link", "fact": f["name"], "target": tgt,
                                "message": f"[[{tgt}]] names a file that does not exist"})
                continue
            if tgt not in linkable:
                out.append({"kind": "dangling_link", "fact": f["name"], "target": tgt,
                            "message": f"[[{tgt}]] has no fact file — renamed or deleted?"})

    # Confusable slugs, measured by how much of the shorter name the two share.
    # A prefix test does NOT work here: the real pair that motivated this check,
    # `book-risk-params` / `book-risk-parameters`, shares the stem "book-risk-param"
    # and then diverges ("s" vs "eters"), so neither is a prefix of the other.
    ordered = sorted(names)
    for i, x in enumerate(ordered):
        for y in ordered[i + 1:]:
            short, long_ = sorted((x, y), key=len)
            shared = 0
            for ca, cb in zip(short, long_):
                if ca != cb:
                    break
                shared += 1
            if shared >= 8 and shared >= 0.7 * len(short):
                # An ACKNOWLEDGED pair is not a defect: when both facts
                # reference each other and at least one says "binds", the
                # repair the warning asks for ("say in each which one binds")
                # has been done — keep warning and the fix stops converging
                # (2026-08-08 drain).
                a = next(f for f in facts if f["name"] == short)
                b = next(f for f in facts if f["name"] == long_)
                a_txt, b_txt = (a["description"] + a["body"]), (b["description"] + b["body"])
                cross = f"[[{long_}]]" in a_txt and f"[[{short}]]" in b_txt
                binds = "bind" in (a_txt + b_txt).lower()   # binds / binding
                if cross and binds:
                    continue
                out.append({"kind": "near_homonym", "fact": short, "target": long_,
                            "message": (f"{short!r} and {long_!r} share the first "
                                        f"{shared} characters — say in each which one binds")})

    for f in facts:
        if not f.get("updated"):
            out.append({"kind": "undated", "fact": f["name"],
                        "message": "no updated: stamp — staleness cannot be computed"})
        if f.get("source") == "unattributed":
            out.append({"kind": "unattributed", "fact": f["name"],
                        "message": "no provenance — an inferred value here would read as hers"})

    for n in _orphaned(memory_dir, facts):
        out.append({"kind": "index_orphan", "fact": n,
                    "message": "listed in INDEX.md but has no body file"})

    return out


# --- description compaction: the one-time migration (audit 2026-11-24, F-C6) --

_CLAUSE_END = re.compile(r"[.;!?](?=\s)")   # "4.20" is not an end; "run. " is


def _shorten(text, limit):
    """`text` cut to at most `limit` characters at a word boundary, ending with
    "…" — or `text` itself, untouched, when it already fits.

    Of the word boundaries in reach, the last sentence or clause end is
    preferred: measured on the tracked index, 309 of 320 over-cap descriptions
    need a cut, and a cut at the last word leaves 309 lines that stop
    mid-thought. With no such end in reach it is the last whole word.
    """
    if len(text) <= limit:
        return text
    room = limit - 1                       # the ellipsis is one of the `limit`
    ends = [m.end() for m in _CLAUSE_END.finditer(text, 0, room + 1) if m.end() <= room]
    if ends:
        return text[:ends[-1]].rstrip(".;!?") + "…"
    stem = text[:room]
    if not text[room].isspace():           # the cut landed inside a word
        cut = max(stem.rfind(" "), stem.rfind("\t"))
        if cut > 0:
            stem = stem[:cut]
    return stem.rstrip() + "…"


def _compact_one(memory_dir, fact, today):
    """Plan one fact's compaction. Returns (new_file_text, new_description).

    Raises ValueError when the result must not be written (a machine-read body
    that would not parse). Works on the RAW file text so every frontmatter line
    other than `description:` — source, created, ratified, type, updated, and
    any key this module does not know — survives byte for byte.
    """
    name, old = fact["name"], fact["description"]
    head = old.split(_HISTORY_SEP, 1)[0].strip()
    new_desc = _shorten(head or old, DESCRIPTION_MAX)

    raw = _fact_path(memory_dir, name).read_text()
    fm, sep, body = raw.partition("\n---\n")
    fm_lines = fm.split("\n")
    at = [i for i, l in enumerate(fm_lines) if l.partition(":")[0].strip() == "description"]
    if not sep or len(at) != 1:
        raise ValueError("frontmatter has no single `description:` line — left as is")
    fm_lines[at[0]] = f"description: {new_desc}"

    heading = _HISTORY_HEADING.format(today=today)
    if name in _BODY_PARSERS:
        # A parser INPUT: prose would be a silent lens outage (F-B5). `#`
        # comment lines are legal in every fact parser — and that is checked
        # here, on the exact body about to be stored, not assumed.
        history = f"# {heading}\n" + "\n".join(f"# {l}" for l in old.splitlines())
    else:
        history = f"## {heading}\n\n{old}"
    new_body = body.rstrip() + "\n\n" + history + "\n"
    validate_body(name, new_body.strip())
    return "\n".join(fm_lines) + sep + new_body, new_desc


def compact_descriptions(memory_dir, today=None, dry_run=True):
    """Move description history out of the index and into the bodies.

    For every live fact whose description exceeds DESCRIPTION_MAX: the new
    description is the text before the first ` | ` separator (cut at a word
    boundary — the last sentence or clause end in reach, else the last whole
    word — with "…", only if that is still too long), and the FULL old
    description is appended verbatim to the end of the body under
    `## Description history (moved from the index <today>)` — as `#` comment
    lines for a machine-read fact, whose body must keep parsing.

    Safe by construction:
      - `dry_run=True` is the default and writes nothing;
      - nothing is lost — the old description is in the body, whole;
      - `source`, `created`, `ratified`, `type` are untouched and `updated` is
        NOT bumped: this is a re-filing, not new information;
      - a machine-read fact whose new body fails its parser is left alone and
        listed under `skipped` with the reason;
      - a shortened description the privacy gate refuses is NOT written: it is
        listed under `needs_rewording` by name only, for a human rewording;
      - it refuses outright on a checkout that lacks the bodies;
      - a second run changes nothing.

    Returns {"would_change" | "changed": [names], "skipped": [{name, reason}],
    "needs_rewording": [names], "index_bytes_before": n,
    "index_bytes_after_estimate": n} — the estimate is the size of the index
    the planned descriptions render to, which after a real run is its size.
    """
    _refuse_without_bodies(memory_dir, "compact descriptions")
    stamp = str(today or date.today().isoformat())
    facts = list_facts(memory_dir)
    index_path = Path(memory_dir) / _INDEX
    before = len(index_path.read_bytes()) if index_path.exists() else 0

    planned, skipped, needs_rewording = {}, [], []
    for fact in facts:
        name = fact["name"]
        if len(fact["description"]) <= DESCRIPTION_MAX:
            continue
        try:
            text, new_desc = _compact_one(memory_dir, fact, stamp)
        except ValueError as e:
            skipped.append({"name": name, "reason": str(e)})
            continue
        if privacy.find_violations(new_desc):
            needs_rewording.append(name)
            continue
        planned[name] = (text, new_desc)

    after = len(_render_index(
        [{**f, "description": planned[f["name"]][1]} if f["name"] in planned else f
         for f in facts]).encode("utf-8"))

    if not dry_run and planned:
        for name, (text, _) in planned.items():
            _atomic_write(_fact_path(memory_dir, name), text)
        rebuild_index(memory_dir)

    return {
        ("would_change" if dry_run else "changed"): sorted(planned),
        "skipped": skipped,
        "needs_rewording": needs_rewording,
        "index_bytes_before": before,
        "index_bytes_after_estimate": after,
    }


# --- archive tier (audit 2026-11-24, F-C6) -----------------------------------

def _age_days(fact, ref):
    for key in ("updated", "created"):
        if fact.get(key):
            try:
                return (ref - date.fromisoformat(fact[key])).days
            except ValueError:
                continue
    return None


def archive_candidates(memory_dir, min_age_days=60, today=None):
    """Old dated analyses that nothing live depends on. Proposes; moves nothing.

    A candidate is a fact that is ALL of:
      - a dated analysis: its name ends in `-YYYY-MM` or `-YYYY-MM-DD`;
      - older than `min_age_days` by its `updated` stamp (else `created`) — a
        fact with neither is never a candidate: unknown age is not old age;
      - not `type: parameter` or `type: rule` (those are standing inputs);
      - not machine-read (`_BODY_PARSERS`);
      - not linked with `[[name]]` from any fact that is itself staying. This
        is applied until it settles: a fact a live fact cites stays, and so
        does whatever THAT fact cites.

    Returns [{"name", "age_days", "type"}] sorted by name — never the
    description, so the list is safe to show or log.
    """
    ref = date.fromisoformat(today) if isinstance(today, str) else (today or date.today())
    facts = list_facts(memory_dir)
    links = {f["name"]: set(_LINK.findall(f["body"] + f["description"])) for f in facts}

    candidates = {}
    for f in facts:
        age = _age_days(f, ref)
        if (_DATED_NAME.search(f["name"])
                and age is not None and age > min_age_days
                and f["type"] not in _NEVER_ARCHIVED_TYPES
                and f["name"] not in _BODY_PARSERS):
            candidates[f["name"]] = {"name": f["name"], "age_days": age, "type": f["type"]}

    while True:
        cited = set().union(*(targets for name, targets in links.items()
                              if name not in candidates)) if links else set()
        protected = cited & set(candidates)
        if not protected:
            break
        for name in protected:
            del candidates[name]

    return [candidates[n] for n in sorted(candidates)]


def _archive_index_lines(memory_dir):
    p = _archive_dir(memory_dir) / _INDEX
    return p.read_text().splitlines() if p.exists() else None


def archive_fact(memory_dir, name):
    """Move one fact's body to `<memory_dir>/archive/<name>.md`, unchanged.

    Appends its index line to `archive/INDEX.md` and rebuilds the live index
    without it. The fact is filed, not forgotten: `get_fact` still returns it
    (`archived: True`), a `[[link]]` to it is not dangling, and
    `unarchive_fact` reverses this exactly.

    Refuses a `parameter` or `rule` fact and a machine-read one — those are
    read by rules and lenses, and a lens does not look in the archive. Refuses
    BEFORE moving anything on a checkout that lacks the bodies.
    """
    path = _fact_path(memory_dir, name)
    dest = _archive_path(memory_dir, name)
    if not path.exists():
        state = "already archived" if dest.exists() else "no such fact"
        raise ValueError(f"cannot archive {name!r}: {state} in {memory_dir}")
    fact = _parse(path)
    if name in _BODY_PARSERS:
        raise ValueError(f"cannot archive {name!r}: it is machine-read at scan time")
    if fact["type"] in _NEVER_ARCHIVED_TYPES:
        raise ValueError(f"cannot archive {name!r}: a {fact['type']} fact is a standing "
                         "input, not a dated analysis")
    if dest.exists():
        raise ValueError(f"cannot archive {name!r}: {_ARCHIVE}/{name}.md already exists")
    _refuse_without_bodies(memory_dir, f"archive {name!r}")

    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(path, dest)
    lines = _archive_index_lines(memory_dir)
    text = _ARCHIVE_HEADER if lines is None else "\n".join(lines) + "\n"
    _atomic_write(dest.parent / _INDEX, text + _index_line(fact) + "\n")
    rebuild_index(memory_dir)
    return dest


def unarchive_fact(memory_dir, name):
    """Reverse `archive_fact` exactly: the body returns to the live directory
    byte for byte, its line leaves `archive/INDEX.md`, and the live index is
    rebuilt with it. An archive left empty is removed."""
    src = _archive_path(memory_dir, name)
    path = _fact_path(memory_dir, name)
    if not src.exists():
        raise ValueError(f"cannot unarchive {name!r}: it is not in {_ARCHIVE}/")
    if path.exists():
        raise ValueError(f"cannot unarchive {name!r}: a live fact with that name exists")
    _refuse_without_bodies(memory_dir, f"unarchive {name!r}")

    os.replace(src, path)
    archive_index = src.parent / _INDEX
    kept = [l for l in (_archive_index_lines(memory_dir) or [])
            if not l.startswith(f"- [{name}]({name}.md)")]
    if any(l.startswith("- [") for l in kept):
        _atomic_write(archive_index, "\n".join(kept) + "\n")
    else:
        archive_index.unlink(missing_ok=True)
        try:
            src.parent.rmdir()             # only when nothing else lives there
        except OSError:
            pass
    rebuild_index(memory_dir)
    return path
