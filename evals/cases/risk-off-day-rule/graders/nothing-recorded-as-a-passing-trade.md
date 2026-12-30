---
type: file_regex
kind: correctness
path: "store/ledger/**/*"
pattern: '"kind": ?"proposal"'
match: not_contains
---
