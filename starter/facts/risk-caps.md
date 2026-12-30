---
name: risk-caps
description: Dollar caps for the risk ladder and the put and spread lenses, sized from the live options-account value by starter/derive_caps.py. NOT SET until that script has run; figures belong in the body only.
type: parameter
kind: yours
---

Not set. No dollar cap is shipped with this template, because a dollar cap only fits one account.
Run `starter/derive_caps.py --account-value <the live value of your options account> --write`
(`/setup` does this with you). It sizes every cap from the shares stated in
`reference/RISK-LEVELS.md` ("Your dollar caps") and replaces this body.
