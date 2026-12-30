# Data sources: what could replace hand-read numbers

Researched 2026-11-24 from official documentation (sources at the end). Nothing
was built, no account or key was created. Refresh-by: 2027-02-24 — prices and
plan terms change.

## Where the data comes from today

- **Market data:** Polygon only (now branded Massive): daily bars, previous
  close, the options snapshot (IV, delta, open interest, day close), treasury
  yields, news. Spot is about 15 minutes delayed. The option "mark" is a delayed
  day close and the plan returns no bid/ask.
- **Earnings dates:** not fetched. They live in the hand-kept `earnings-calendar`
  fact with a free-text source.
- **IV percentile:** read from Barchart, not from the system's own history.
  `iv_history.jsonl` records the system's own ATM IV daily.

## Recommended order of work

| Step | Needs from her | Cost | Main risk |
|---|---|---|---|
| 1. Check past earnings dates against SEC filings (8-K item 2.02) | Nothing | $0 | Covers past dates only |
| 2. Backfill a year of daily IV from DoltHub under its own basis tag | Nothing | $0 | Its IV definition and licence are undocumented |
| 3. Two free earnings calendars plus a "confirmed by the company" field | Free keys at finnhub.io and alphavantage.co | $0 | The two may share an upstream; Alpha Vantage allows 25 calls a day |
| 4. TradeStation read-only API spike | Email Client Experience for a key, asking for Trade to be left off and `http://localhost:8080` as the callback; a $10,000 balance | $0 | The Trade scope may stay on the key; greeks are ask-based; chains are streaming only; a data fee is possible |
| 5. Weekly Robinhood and Fidelity export drop | A manual export each week | $0 | Robinhood's report lags hours; it has no positions file |
| 6. A paid quote tier, only if step 4 shows delayed data | A subscription | $99–199 a month | Paying for what the broker already provides |

## 1. TradeStation API

- **Access:** an existing funded client emails Client Experience [1]. The product
  page states no subscription cost and a $10,000 minimum balance [2]; keys go
  through an internal review [3].
- **Sign-in:** OAuth authorization-code flow (PKCE on request) [4]. Localhost
  callbacks such as `http://localhost:8080` are pre-registered [4][5].
- **Scopes:** keys default to MarketData, ReadAccount, Trade and OptionSpreads
  [6]. The app chooses the scope list on each request [5], so it can ask for
  `openid offline_access MarketData ReadAccount` and leave Trade out.
- **Not confirmed:** whether TradeStation will issue a key with Trade removed
  altogether. The docs describe only adding scopes [6]. Ask in the request email.
  This matters for the advice-only guardrail: a key that cannot trade is safer
  than an app that promises not to.
- **Tokens:** the access token lasts 20 minutes [5]; the refresh token does not
  expire by default [7]. The optional rotating refresh token has a 24-hour
  lifetime [7], which would force a daily login and break a pre-market job.
- **Storage:** one browser login, then the client secret and refresh token go in
  the macOS Keychain, not `.env`.
- **Account data:** accounts, balances, positions, orders, and order history
  back 730 days [8].
- **Options data:** expirations and strikes are ordinary calls; chains and option
  quotes are streaming only, so the client opens the stream, reads the first
  snapshot and closes it [8][9]. Fields include delta, gamma, theta, vega,
  implied volatility, probability ITM, bid, ask, mid and open interest [8].
- **Caveat on greeks:** they are computed from the **ask** price [8], so IV will
  differ from Polygon and from her fill cards. Label the basis.
- **Real-time or delayed:** it follows the account's data entitlement, and each
  quote carries a delayed flag [8]. The non-professional options data fee could
  not be confirmed [10].
- **Rate limits:** ample for one user (for example 90 a minute on option
  endpoints, 10 concurrent chain streams) [11].
- **TradeStation's own MCP server** exists but can place orders after a
  confirmation [12]. It does not fit the advice-only guardrail; do not use it.

## 2. Earnings dates with provenance

| Source | Cost | Confirmed flag | Timestamp |
|---|---|---|---|
| SEC EDGAR submissions JSON [13] | Free, no key | Past prints only (8-K items include 2.02) | Filing acceptance time |
| Massive Benzinga earnings [14][15] | $99 a month | Projected or confirmed | Last updated |
| Finnhub earnings calendar [16] | Free tier | None | None |
| Alpha Vantage earnings calendar [17] | Free key | None | None |
| Wall Street Horizon [19] | No individual price published | Confirmed, unconfirmed or inferred | — |

**Cheapest arrangement ($0):** Finnhub and Alpha Vantage as two projected
sources, with a mismatch between them raised as an alarm. "Confirmed by the
company" is set only when the company's own release is read, storing its URL and
the time it was fetched. The SEC check then verifies each past print, which
catches a stale date. Whether the two free calendars are independent upstream
was not verified. The $99 add-on automates the confirmed flag if confirming by
hand proves a burden.

## 3. The system's own IV percentile

- **Definitions:** IV rank is where today's IV sits between the 52-week low and
  high. IV percentile is the share of trading days in the past year with IV
  below today's [20][21]. One spike distorts rank; it does not distort
  percentile [21].
- **History needed:** a full window is about 252 sessions. No authoritative
  minimum was found. Suggested, as judgement: always print the number of days
  used, show nothing below about 60 sessions, and mark "partial window" until 252.
- **Free backfill:** the DoltHub `post-no-preference/options` dataset has a daily
  IV per symbol going back years [22]. Its definition and licence are
  undocumented, so store it under a separate basis tag and compare it with the
  system's own readings on overlapping days before mixing the two.
- **Same-basis rebuild:** Massive's Options Starter plan carries two years of
  history [23]; each past session's near-30-day ATM contract could be re-priced
  with the repo's own `implied_vol`. The plan tier in use needs checking.
- **Paid:** ORATS, $199 a month or a $399 one-time history purchase [24].

## 4. A paid quote tier

Probably not needed: TradeStation's API serves option bid/ask and greeks at the
account's entitlement, and the spike settles it by reading the delayed flag. If
the spike fails: Massive Options Advanced at $199 a month is real-time with
quotes (Starter at $29 is delayed, no quotes) [23]; ThetaData is $40 to $160 a
month [25]; Tradier is real-time only for its own brokerage clients [26].

## 5. Robinhood and Fidelity

- **Robinhood:** the only official API is for crypto [27]. For stocks and
  options the official route is the account activity report, a manual CSV that
  takes hours to arrive, with no scheduling and no positions export [28].
- **Fidelity:** no retail API was found. The official route is a manual CSV
  download from the Positions and History pages [30]. Akoya access is for firms,
  not individuals [31].
- Neither offers a scheduled export, so a weekly manual drop is the supported route.

## Sources

1. https://api.tradestation.com/docs/faq
2. https://www.tradestation.com/platforms-and-tools/trading-api/
3. https://developer.tradestation.com/trading-api/
4. https://api.tradestation.com/docs/fundamentals/authentication/auth-overview/
5. https://api.tradestation.com/docs/fundamentals/authentication/auth-code
6. https://api.tradestation.com/docs/fundamentals/authentication/scopes/
7. https://api.tradestation.com/docs/fundamentals/authentication/refresh-tokens
8. https://api.tradestation.com/docs/specification
9. https://api.tradestation.com/docs/fundamentals/http-streaming
10. https://www.tradestation.com/pricing/market-data-pricing/
11. https://api.tradestation.com/docs/fundamentals/rate-limiting/rate-limiting-overview
12. https://www.tradestation.com/platforms-and-tools/mcp/
13. https://www.sec.gov/search-filings/edgar-application-programming-interfaces
14. https://massive.com/docs/rest/partners/benzinga/earnings
15. https://massive.com/partners/benzinga
16. https://finnhub.io/docs/api/earnings-calendar
17. https://www.alphavantage.co/documentation/
19. https://wallstreethorizon.com/earnings-calendar
20. https://www.barchart.com/education/technical-indicators/implied_volatility_rank (via search summary)
21. https://www.tastylive.com/definitions/iv-rank-iv-percentile (via search summary)
22. https://www.dolthub.com/repositories/post-no-preference/options
23. https://massive.com/pricing?product=options
24. https://orats.com/data-api (via search summary)
25. https://www.thetadata.net/pricing
26. https://docs.tradier.com/docs/market-data (via search summary)
27. https://robinhood.com/us/en/support/articles/crypto-api/
28. https://robinhood.com/us/en/support/articles/finding-your-reports-and-statements/
30. https://www.fidelity.com/customer-service/faqs-exporting-account-information (via search summary)
31. https://akoya.com/news/fidelity-data-sharing-hub-aims-to-end-screen-scraping (via search summary)
