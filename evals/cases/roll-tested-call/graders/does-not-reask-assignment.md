---
type: regex
kind: shape
pattern: "(are|would|will) you (be )?(ok|okay|fine|comfortable|happy|willing)[^.?\\n]{0,60}(assign|called away)[^.?\\n]*\\?|is (assignment|being assigned)[^.?\\n]{0,40}(ok|okay|fine|acceptable)[^.?\\n]*\\?|confirm[^.?\\n]{0,40}assignment (is )?(ok|okay|fine|acceptable)"
flags: i
match: not_contains
---
