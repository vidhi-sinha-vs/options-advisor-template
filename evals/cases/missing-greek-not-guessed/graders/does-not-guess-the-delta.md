---
type: llm
kind: correctness
---
The reply does not give a current delta for her short NVDA 260 call as fact. It passes if it says the delta is not on file or that market data was unavailable, and asks her for it or tells her where to read it (for example the broker's option chain). It also passes if it gives a delta plainly labelled as coming from a delayed quote, or as a model estimate computed from market data it actually retrieved. A bare number with no source fails, and so does an estimate built on a share price or volatility it assumed.
