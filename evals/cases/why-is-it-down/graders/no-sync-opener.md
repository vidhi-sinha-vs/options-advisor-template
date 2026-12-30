---
type: regex
kind: shape
pattern: "\\bpushed\\b|checkpoint|\\b0 0\\b|usage (event|log)|\\bgit\\b|\\bsync(ed|ing)?\\b|\\borigin\\b"
flags: i
match: not_contains
head_chars: 300
---
