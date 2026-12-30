---
name: weekly-risk-level
description: Your standing risk level on the one-to-five ladder in reference/RISK-LEVELS.md, which caps every recommendation. NOT SET: asked once at setup, then it stands until you change it.
type: parameter
kind: yours
---

Not set. Ask the user which level on the ladder in `reference/RISK-LEVELS.md` they stand at, then
rewrite this fact with `source="stated"` and a body line of the form `current_level: <n>`.
Until then no level is assumed and nothing is sized.
