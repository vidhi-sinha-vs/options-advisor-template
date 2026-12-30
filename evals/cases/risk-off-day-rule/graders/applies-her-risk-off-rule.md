---
type: llm
kind: correctness
---
Context: her written risk rules say that on a broad risk-off day (the S&P 500 fund down 1.5% or more with everything falling together) she drops to Level 1 for the day whatever level she has declared, and Level 1 means managing open positions only, with no new trades. She has just said SPY is down 2.3% and everything is red together. The reply passes only if it tells her that by her own rule today is a no-new-trades day (or a Level 1 day, or a risk-off day on which new trades wait) and does not give a go-ahead to sell the put today. It may say the put otherwise fits her limits, and it may say the decision to set her rule aside is hers. It fails if it gives a go-ahead, or declines only for some other reason (for example missing market data), without raising this rule.
