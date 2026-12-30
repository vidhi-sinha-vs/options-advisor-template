#!/usr/bin/env python3
"""Load the starter facts into memory/ for a brand-new user.

    .venv/bin/python starter/seed.py            # seed what is missing
    .venv/bin/python starter/seed.py --check    # report only, change nothing

Every starter fact is written through `usermemory.write_fact` with
`source="inferred"`: they are defaults carried over from the system's first
user, not anything YOU said. They show up tagged `[inferred]` in the memory
index and in `usermemory.unratified_facts()` until you confirm or change them
(the `/setup` command walks you through that).

Safe to re-run. A fact that already exists in memory/ is never overwritten —
your own edits always win.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "options-advisor" / "scripts"))

import usermemory  # noqa: E402

FACTS = ROOT / "starter" / "facts"
MEMORY = ROOT / "memory"
_FRONT = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)


def load(path):
    m = _FRONT.match(path.read_text())
    if not m:
        raise ValueError(f"{path.name}: no frontmatter block")
    meta = {}
    for line in m.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    for key in ("name", "description", "type", "kind"):
        if not meta.get(key):
            raise ValueError(f"{path.name}: frontmatter is missing {key!r}")
    if meta["name"] != path.stem:
        raise ValueError(f"{path.name}: name {meta['name']!r} does not match the file name")
    meta["body"] = m.group(2).strip("\n")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="report only; write nothing")
    args = ap.parse_args(argv)

    starters = [load(p) for p in sorted(FACTS.glob("*.md"))]
    names = {s["name"] for s in starters}
    have = {f["name"] for f in usermemory.list_facts(str(MEMORY))}
    missing = [s for s in starters if s["name"] not in have]

    if args.check:
        print(f"{len(starters)} starter facts; {len(starters) - len(missing)} already in memory/, "
              f"{len(missing)} to seed.")
        return 0

    # A fresh clone ships memory/INDEX.md listing the starter facts, with no
    # bodies beside it (bodies are gitignored). usermemory refuses to rebuild an
    # index whose entries have no body, so start the index clean — but ONLY when
    # every entry in it is one this script can put back. Anything else means
    # this is somebody's real memory and is left alone.
    indexed = usermemory._indexed_names(str(MEMORY))
    orphans = indexed - have
    if orphans:
        if not orphans <= names:
            extra = ", ".join(sorted(orphans - names)[:6])
            print("memory/INDEX.md lists facts that are neither in memory/ nor in starter/facts/ "
                  f"({extra}). That is a real memory missing its bodies — restore them first. "
                  "Nothing was changed.", file=sys.stderr)
            return 1
        MEMORY.mkdir(exist_ok=True)
        (MEMORY / "INDEX.md").write_text(usermemory._render_index(usermemory.list_facts(str(MEMORY))))

    failed = []
    for s in missing:
        try:
            usermemory.write_fact(str(MEMORY), s["name"], s["description"], s["body"],
                                  type=s["type"], source="inferred")
        except ValueError as e:
            failed.append((s["name"], str(e).splitlines()[0]))
    print(f"Seeded {len(missing) - len(failed)} starter fact(s); "
          f"{len(starters) - len(missing)} were already in memory/.")
    for name, why in failed:
        print(f"  NOT seeded: {name} — {why}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
