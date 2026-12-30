export const meta = {
  name: 'options-advisor-deep-research',
  description: 'Tiered research harness — fan-out web searches, fetch sources, adversarially verify claims, synthesize a cited report. Tiers: deep (5 angles, 15 fetches, 25 claims, ~100 agents) and lite (3 angles, 8 fetches, 12 claims, ~50 agents) for narrower questions. Both tiers use 3-vote adversarial verification — lite narrows breadth, never verification depth.',
  whenToUse: 'When the user wants a multi-source, fact-checked research report. ALWAYS invoke the directing-research skill FIRST — it frames the question around the decision it serves and picks the tier (ask the user lite vs deep when not obvious). Pass args as {question: "<framed question>", tier: "lite"|"deep"}; a bare string is treated as deep.',
  phases: [{"title":"Scope","detail":"Decompose question (from args) into search angles (5 deep / 3 lite)"},{"title":"Search","detail":"Parallel WebSearch agents, one per angle"},{"title":"Fetch","detail":"URL-dedup, fetch top sources, extract falsifiable claims; checkpoint claim pool to disk"},{"title":"Verify","detail":"3-vote adversarial verification per claim (both tiers, need 2/3 refutes to kill); checkpoint verdicts to disk"},{"title":"Synthesize","detail":"Merge semantic dupes, rank by confidence, cite sources"}],
}

// deep-research: Scope → pipeline(Search → URL-dedup → Fetch+Extract) → Verify → Synthesize
// Ported from bughunter architecture. WebSearch/WebFetch instead of git/grep.
// Invoke via Workflow({scriptPath, args: {question: '<q>', tier: 'lite'|'deep'}}).
//
// MODEL TIERING (always on): cheap models for high-fan-out, mechanical stages
// (search, fetch/extract, verify votes); reserve the smart model for the two
// judgment-heavy endpoints (Scope decomposition, Synthesis) by omitting the
// override so they inherit the session model. Tune via TIER_* below.
const TIER_SEARCH = 'sonnet'   // web search fan-out — mechanical
const TIER_FETCH  = 'sonnet'   // URL fetch + claim extraction — mechanical
const TIER_VERIFY = 'sonnet'   // per-claim adversarial votes — high fan-out
// Scope + Synthesize: NO model override → inherit smart session model.

// ─── Tiers — deep for broad/contested questions, lite for narrow decision-critical ones.
// Both tiers keep 3-vote/2-refute verification: single-vote was tried and rejected —
// persuasiveness ≠ correctness is a VERIFIED failure mode (one swayed verifier flips a
// claim alone; research/2026-06-27-llm-research-execution-guardrails.md F1/F3). Lite saves by
// narrowing breadth (angles/fetches/claims), never verification depth. ───
const TIERS = {
  deep: { angles: 5, votes: 3, refute: 2, maxFetch: 15, maxVerify: 25 },
  lite: { angles: 3, votes: 3, refute: 2, maxFetch: 8,  maxVerify: 12 },
}
const A = (() => {
  if (typeof args !== "string") return args || {}
  const s = args.trim()
  if (s.startsWith("{")) {  // a JSON-encoded {question,...} string unwraps — otherwise
    try {                   // the whole JSON becomes the question and tier silently
      const p = JSON.parse(s)  // defaults to deep (observed 2026-07-14, ~2x run cost)
      if (p && typeof p === "object" && typeof p.question === "string") return p
    } catch {}
  }
  return { question: args }
})()
const TIER = TIERS[A.tier] ? A.tier : "deep"
if (A.tier && !TIERS[A.tier]) log(`Unknown tier ${JSON.stringify(A.tier)} — defaulting to deep`)
const N_ANGLES = TIERS[TIER].angles
const VOTES_PER_CLAIM = TIERS[TIER].votes
const REFUTATIONS_REQUIRED = TIERS[TIER].refute
const MAX_FETCH = TIERS[TIER].maxFetch
const MAX_VERIFY_CLAIMS = TIERS[TIER].maxVerify

// ─── Schemas ───
const SCOPE_SCHEMA = {
  type: "object", required: ["question", "angles", "summary"],
  properties: {
    question: { type: "string" },
    summary: { type: "string" },
    angles: { type: "array", minItems: 3, maxItems: 6, items: {
      type: "object", required: ["label", "query"],
      properties: {
        label: { type: "string" },
        query: { type: "string" },
        rationale: { type: "string" },
      },
    }},
  },
}
const SEARCH_SCHEMA = {
  type: "object", required: ["results"],
  properties: {
    results: { type: "array", maxItems: 6, items: {
      type: "object", required: ["url", "title", "relevance"],
      properties: {
        url: { type: "string" },
        title: { type: "string" },
        snippet: { type: "string" },
        relevance: { enum: ["high", "medium", "low"] },
      },
    }},
  },
}
const EXTRACT_SCHEMA = {
  type: "object", required: ["claims", "sourceQuality"],
  properties: {
    sourceQuality: { enum: ["primary", "secondary", "blog", "forum", "unreliable"] },
    publishDate: { type: "string" },
    fetchedUrl: { type: "string" },
    claims: { type: "array", maxItems: 5, items: {
      type: "object", required: ["claim", "quote", "importance"],
      properties: {
        claim: { type: "string" },
        quote: { type: "string" },
        importance: { enum: ["central", "supporting", "tangential"] },
      },
    }},
  },
}
const VERDICT_SCHEMA = {
  type: "object", required: ["refuted", "evidence", "confidence"],
  properties: {
    refuted: { type: "boolean" },
    evidence: { type: "string" },
    confidence: { enum: ["high", "medium", "low"] },
    counterSource: { type: "string" },
  },
}
const REPORT_SCHEMA = {
  type: "object", required: ["summary", "findings", "caveats"],
  properties: {
    summary: { type: "string" },
    findings: { type: "array", items: {
      type: "object", required: ["claim", "confidence", "sources", "evidence"],
      properties: {
        claim: { type: "string" },
        confidence: { enum: ["high", "medium", "low"] },
        sources: { type: "array", items: { type: "string" } },
        evidence: { type: "string" },
        vote: { type: "string" },
      },
    }},
    caveats: { type: "string" },
    openQuestions: { type: "array", items: { type: "string" } },
  },
}

// ─── Phase 0: Scope — decompose question into search angles ───
phase("Scope")
const QUESTION = (typeof A.question === "string" && A.question.trim()) || ""
if (!QUESTION) {
  return { error: "No research question provided. Pass it as args: Workflow({scriptPath, args: {question: '<question>', tier: 'lite'|'deep'}})." }
}
log("Tier: " + TIER + " (" + N_ANGLES + " angles, " + VOTES_PER_CLAIM + "-vote verify, ≤" + MAX_FETCH + " fetches)")
const scope = await agent(
  "Decompose this research question into complementary search angles.\n\n" +
  "## Question\n" + QUESTION + "\n\n" +
  "## Task\n" +
  "Generate " + N_ANGLES + " distinct web search queries that together cover the question from different angles. Pick angles that suit the question's domain. Examples:\n" +
  "- broad/primary  · academic/technical  · recent news  · contrarian/skeptical  · practitioner/implementation\n" +
  "- For medical: anatomy · common causes · serious differentials · authoritative refs · red flags\n" +
  "- For tech: state-of-art · benchmarks · limitations · industry adoption · cost/tradeoffs\n\n" +
  "Make queries specific enough to surface high-signal results. Avoid redundancy.\n" +
  "Return: the question (verbatim or lightly normalized), a 1-2 sentence decomposition strategy, and the angles.\n\nStructured output only.",
  { label: "scope", schema: SCOPE_SCHEMA }
)
if (!scope) {
  return { error: "Scope agent returned no result — cannot decompose the research question." }
}
log("Q: " + QUESTION.slice(0, 80) + (QUESTION.length > 80 ? "…" : ""))
log("Decomposed into " + scope.angles.length + " angles: " + scope.angles.map(a => a.label).join(", "))

// ─── Dedup state — accumulates across searchers as they complete ───
const normURL = u => {
  try {
    const p = new URL(u)
    return (p.hostname.replace(/^www\./, "") + p.pathname.replace(/\/$/, "")).toLowerCase()
  } catch { return u.toLowerCase() }
}
const seen = new Map()
const dupes = []
const budgetDropped = []
const relRank = { high: 0, medium: 1, low: 2 }
let fetchSlots = MAX_FETCH

// ─── Checkpoints — partial results hit disk BEFORE the fragile phases run, so a
// session-limit kill mid-verify loses votes, not the claim pool. Recovery order:
// resumeFromRunId first (cached prefix replays free), these files as fallback.
// Non-fatal by design: a failed checkpoint never kills the run.
const SLUG = QUESTION.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "").slice(0, 60) || "run"
const checkpoint = (name, data, ph) => agent(
  "Persist a research checkpoint (recovery artifact for a possibly-dying run).\n" +
  "Write the JSON below VERBATIM to the file `research/.runs/" + SLUG + "." + name + ".json` " +
  "relative to the repository root (create the directory first if needed; overwrite if it exists).\n" +
  "Then reply with the single word: ok\n\n" + JSON.stringify(data),
  { label: "ckpt:" + name, phase: ph, agentType: "general-purpose", model: "haiku", effort: "low" }
).catch(e => { log("checkpoint " + name + " failed (non-fatal): " + (e && e.message || e)); return null })

// ─── Prompts ───
const SEARCH_PROMPT = (angle) =>
  "## Web Searcher: " + angle.label + "\n\n" +
  "Research question: \"" + QUESTION + "\"\n\n" +
  "Your angle: **" + angle.label + "** — " + (angle.rationale || "") + "\n" +
  "Search query: `" + angle.query + "`\n\n" +
  "## Task\nUse WebSearch with the query above (or a refined version). Return the top 4-6 most relevant results.\n" +
  "Rank by relevance to the ORIGINAL question, not just the search query. Skip obvious SEO spam/content farms.\n" +
  "Include a short snippet capturing why each result is relevant.\n\nStructured output only."

const FETCH_PROMPT = (source, angle) =>
  "## Source Extractor\n\n" +
  "Research question: \"" + QUESTION + "\"\n\n" +
  "Fetch and extract key claims from this source:\n" +
  "**URL:** " + source.url + "\n**Title:** " + source.title + "\n**Found via:** " + angle + " search\n\n" +
  "## Task\n1. Use WebFetch to retrieve the page content.\n" +
  "2. Assess source quality: primary research/institution? secondary reporting? blog/opinion? forum? unreliable?\n" +
  "3. Extract 2-5 FALSIFIABLE claims that bear on the research question. Each claim must:\n" +
  "   - be a concrete, checkable statement (not vague generalities)\n" +
  "   - include a direct quote from the source as support\n" +
  "   - be rated central/supporting/tangential to the research question\n" +
  "4. Note publish date if available.\n\n" +
  "If WebFetch fails (timeout, SSL error, paywall, empty/irrelevant page): do ONE WebSearch for an alternative source of the SAME material (press coverage of the same page/announcement, a cached or mirrored copy) and extract from that instead, setting fetchedUrl to the substitute URL. Only if that also fails, return claims: [] and sourceQuality: \"unreliable\".\n\nStructured output only."

const VERIFY_PROMPT = (claim, v) =>
  "## Adversarial Claim Verifier (voter " + (v + 1) + "/" + VOTES_PER_CLAIM + ")\n\n" +
  "Be SKEPTICAL. Try to REFUTE this claim. ≥" + REFUTATIONS_REQUIRED + "/" + VOTES_PER_CLAIM + " refutations kill it.\n\n" +
  "## Research question\n" + QUESTION + "\n\n" +
  "## Claim under review\n\"" + claim.claim + "\"\n\n" +
  "**Source:** " + claim.sourceUrl + " (" + claim.sourceQuality + ")\n" +
  "**Supporting quote:** \"" + claim.quote + "\"\n\n" +
  "## Checklist\n" +
  "1. Is the claim actually supported by the quote, or is it an overreach/misread?\n" +
  "2. WebSearch for contradicting evidence — does any credible source dispute or heavily qualify this?\n" +
  "3. Is the source quality sufficient for the claim's strength? (extraordinary claims need primary sources)\n" +
  "4. Is the claim outdated? (check dates — old claims about fast-moving fields are suspect)\n" +
  "5. Is this a marketing claim / press release / cherry-picked benchmark / forum speculation?\n\n" +
  "**refuted=true** if: unsupported by quote / contradicted / low-quality source for strong claim / outdated / marketing fluff.\n" +
  "**refuted=false** ONLY if: claim is well-supported, current, and source quality matches claim strength.\n" +
  "Default to refuted=true if uncertain.\n" +
  "Persuasiveness is NOT correctness: weight grounded evidence over confident, forceful, or fluent prose — a well-written source is not a verified source.\n\nStructured output only. Evidence MUST be specific."

// ─── Pipeline: search → dedup → fetch+extract (no barrier) ───
const searchResults = await pipeline(
  scope.angles,

  angle => agent(SEARCH_PROMPT(angle), {
    label: "search:" + angle.label, phase: "Search", schema: SEARCH_SCHEMA, model: TIER_SEARCH
  }).then(r => {
    if (!r) return null
    log(angle.label + ": " + r.results.length + " results")
    return { angle: angle.label, results: r.results }
  }),

  searchResult => {
    const sorted = [...searchResult.results].sort((a, b) => relRank[a.relevance] - relRank[b.relevance])
    const novel = sorted.filter(r => {
      const key = normURL(r.url)
      if (seen.has(key)) {
        dupes.push({ ...r, angle: searchResult.angle, dupOf: seen.get(key) })
        return false
      }
      if (fetchSlots <= 0 && relRank[r.relevance] >= 1) {
        budgetDropped.push({ ...r, angle: searchResult.angle })
        return false
      }
      seen.set(key, { angle: searchResult.angle, title: r.title })
      fetchSlots--
      return true
    })
    if (novel.length < searchResult.results.length) {
      log(searchResult.angle + ": " + novel.length + " novel (" + (searchResult.results.length - novel.length) + " filtered)")
    }
    return parallel(
      novel.map(source => () => {
        let host = "unknown"
        try { host = new URL(source.url).hostname.replace(/^www\./, "") } catch {}
        return agent(FETCH_PROMPT(source, searchResult.angle), {
          label: "fetch:" + host,
          phase: "Fetch",
          schema: EXTRACT_SCHEMA,
          model: TIER_FETCH,
        }).then(ext => {
          // User-skip → null; drop it (filtered by searchResults.flat().filter(Boolean))
          // rather than throwing into .catch() and mislabeling it "unreliable".
          if (!ext) return null
          const realUrl = ext.fetchedUrl || source.url
          return {
            url: realUrl, title: source.title, angle: searchResult.angle,
            sourceQuality: ext.sourceQuality, publishDate: ext.publishDate,
            claims: ext.claims.map(c => ({ ...c, sourceUrl: realUrl, sourceQuality: ext.sourceQuality })),
          }
        }).catch(e => {
          log("fetch failed: " + source.url + " — " + (e.message || e))
          return { url: source.url, title: source.title, angle: searchResult.angle, sourceQuality: "unreliable", claims: [] }
        })
      })
    )
  }
)

const allSources = searchResults.flat().filter(Boolean)
const allClaims = allSources.flatMap(s => s.claims)
const impRank = { central: 0, supporting: 1, tangential: 2 }
const qualRank = { primary: 0, secondary: 1, blog: 2, forum: 3, unreliable: 4 }

const rankedClaims = [...allClaims]
  .sort((a, b) => (impRank[a.importance] - impRank[b.importance]) || (qualRank[a.sourceQuality] - qualRank[b.sourceQuality]))
  .slice(0, MAX_VERIFY_CLAIMS)

log("Fetched " + allSources.length + " sources → " + allClaims.length + " claims → verifying top " + rankedClaims.length)

// Claim pool is the expensive artifact — land it on disk before verify can die.
await checkpoint("claims", {
  question: QUESTION, tier: TIER,
  sources: allSources.map(s => ({ url: s.url, quality: s.sourceQuality, angle: s.angle, claimCount: s.claims.length })),
  claims: rankedClaims,
}, "Fetch")

if (rankedClaims.length === 0) {
  return {
    question: QUESTION,
    summary: "No claims extracted. " + allSources.length + " sources fetched, all empty/failed. " + dupes.length + " URL dupes, " + budgetDropped.length + " budget-dropped.",
    findings: [], refuted: [], sources: allSources.map(s => ({ url: s.url, quality: s.sourceQuality })),
    stats: { angles: scope.angles.length, sources: allSources.length, claims: 0, dupes: dupes.length },
  }
}

// ─── Verify: 3-vote adversarial ───
// Barrier here is intentional — claim pool must be fully assembled before ranking/verification.
phase("Verify")
const voted = (await parallel(
  rankedClaims.map(claim => () =>
    parallel(
      Array.from({ length: VOTES_PER_CLAIM }, (_, v) => () =>
        agent(VERIFY_PROMPT(claim, v), {
          label: "v" + v + ":" + claim.claim.slice(0, 40),
          phase: "Verify",
          schema: VERDICT_SCHEMA,
          model: TIER_VERIFY,
        })
      )
    ).then(verdicts => {
      // A vote can be null (user-skip or agent error) — treat as abstain.
      const valid = verdicts.filter(Boolean)
      const refuted = valid.filter(v => v.refuted).length
      // Three buckets, not two. Adjudicated = a quorum of valid votes came back.
      // Without a quorum (session-limit kill, API failures) the claim is
      // UNADJUDICATED — it must be neither confirmed NOR reported as refuted
      // (a killed run once surfaced 0-0 votes as "all refuted").
      const abstained = VOTES_PER_CLAIM - valid.length
      const adjudicated = valid.length >= REFUTATIONS_REQUIRED
      const survives = adjudicated && refuted < REFUTATIONS_REQUIRED
      log("\"" + claim.claim.slice(0, 50) + "…\": " + (valid.length - refuted) + "-" + refuted + (abstained > 0 ? " (" + abstained + " abstain)" : "") + " " + (survives ? "✓" : adjudicated ? "✗" : "?"))
      return { ...claim, verdicts: valid, refutedVotes: refuted, adjudicated, survives }
    })
  )
)).filter(Boolean)

const confirmed = voted.filter(c => c.survives)
const killed = voted.filter(c => c.adjudicated && !c.survives)
const unadjudicated = voted.filter(c => !c.adjudicated)
log("Verify done: " + voted.length + " claims → " + confirmed.length + " confirmed, " + killed.length + " killed" + (unadjudicated.length > 0 ? ", " + unadjudicated.length + " unadjudicated (no vote quorum — resume to re-verify)" : ""))

// ─── Output shapes — built BEFORE synthesis so the verified-layer checkpoint and
// every return path share them; the verified layer is the real asset. ───
const confirmedOut = confirmed.map(c => {
  const best = c.verdicts.find(v => !v.refuted) || {}
  return {
    claim: c.claim, source: c.sourceUrl, quality: c.sourceQuality, quote: c.quote,
    confidence: best.confidence || null, evidence: best.evidence || null,
    vote: (c.verdicts.length - c.refutedVotes) + "-" + c.refutedVotes,
  }
})
const refutedOut = killed.map(c => ({ claim: c.claim, vote: (c.verdicts.length - c.refutedVotes) + "-" + c.refutedVotes, source: c.sourceUrl }))
const unadjudicatedOut = unadjudicated.map(c => ({ claim: c.claim, source: c.sourceUrl, quote: c.quote, validVotes: c.verdicts.length }))
const sourcesOut = allSources.map(s => ({ url: s.url, quality: s.sourceQuality, angle: s.angle, claimCount: s.claims.length }))
const baseStats = {
  tier: TIER,
  angles: scope.angles.length, sourcesFetched: allSources.length, claimsExtracted: allClaims.length,
  claimsVerified: voted.length, confirmed: confirmed.length, killed: killed.length, unadjudicated: unadjudicated.length,
  urlDupes: dupes.length, budgetDropped: budgetDropped.length,
  agentCalls: 1 + scope.angles.length + allSources.length + (voted.length * VOTES_PER_CLAIM) + 2 + 1,
}

await checkpoint("verified", {
  question: QUESTION, tier: TIER,
  confirmed: confirmedOut, refuted: refutedOut, unadjudicated: unadjudicatedOut,
}, "Verify")

if (confirmed.length === 0) {
  return {
    question: QUESTION,
    summary: "0 of " + voted.length + " claims confirmed: " + killed.length + " refuted, " + unadjudicated.length + " unadjudicated."
      + (unadjudicated.length > 0
        ? " Unadjudicated claims lacked a vote quorum (likely a killed/limited run) — resume with resumeFromRunId to re-verify them; do NOT read them as refuted."
        : " Research inconclusive — sources may be low-quality or claims overstated."),
    findings: [],
    refuted: refutedOut,
    unadjudicated: unadjudicatedOut,
    sources: sourcesOut,
    stats: { ...baseStats, afterSynthesis: 0 },
  }
}

// ─── Synthesize ───
phase("Synthesize")
const confRank = { high: 0, medium: 1, low: 2 }
const block = confirmed.map((c, i) => {
  const best = c.verdicts.filter(v => !v.refuted).sort((a, b) => confRank[a.confidence] - confRank[b.confidence])[0]
  return "### [" + i + "] " + c.claim + "\n" +
    "Vote: " + (c.verdicts.length - c.refutedVotes) + "-" + c.refutedVotes + " · Source: " + c.sourceUrl + " (" + c.sourceQuality + ")\n" +
    "Quote: \"" + c.quote + "\"\nVerifier evidence (" + best.confidence + "): " + best.evidence + "\n"
}).join("\n")

const killedBlock = killed.length > 0
  ? "\n## Refuted claims (for transparency)\n" +
    killed.map(c => "- \"" + c.claim + "\" (" + c.sourceUrl + ", vote " + (c.verdicts.length - c.refutedVotes) + "-" + c.refutedVotes + ")").join("\n")
  : ""

const unadjBlock = unadjudicated.length > 0
  ? "\n## Unadjudicated claims (no vote quorum — neither verified nor refuted; note them in caveats, do NOT present as findings)\n" +
    unadjudicated.map(c => "- \"" + c.claim + "\" (" + c.sourceUrl + ")").join("\n")
  : ""

const report = await agent(
  "## Synthesis: research report\n\n" +
  "**Question:** " + QUESTION + "\n\n" +
  confirmed.length + " claims survived " + VOTES_PER_CLAIM + "-vote adversarial verification. Merge semantic duplicates and synthesize.\n\n" +
  "## Confirmed claims\n" + block + "\n" + killedBlock + unadjBlock + "\n\n" +
  "## Instructions\n" +
  "1. Identify claims that say the same thing — merge them, combine their sources.\n" +
  "2. Group related claims into coherent findings. Each finding should directly address the research question.\n" +
  "3. Assign confidence per finding: high (multiple primary sources, unanimous votes), medium (secondary sources or split votes), low (single source or blog-quality).\n" +
  "4. Write a 3-5 sentence executive summary answering the research question.\n" +
  "5. Note caveats: what's uncertain, what sources were weak, what time-sensitivity applies.\n" +
  "6. List 2-4 open questions that emerged but weren't answered.\n\nStructured output only.",
  { label: "synthesize", schema: REPORT_SCHEMA }
)

// ─── Assemble — the verified layer is the real asset, synthesis is just formatting ───
// The confirmed+refuted claims cost the entire run to produce; the synthesis agent
// only merges/formats them. A flaky synthesis must NEVER discard them. So we ALWAYS
// return the raw verified layer (confirmed + refuted + unadjudicated) on EVERY path,
// and only layer the merged report on top when it's genuinely real. The same layer
// was already checkpointed to research/.runs/ before synthesis started.
// A synthesis is only trusted if it's non-null, has findings, has a real summary, AND
// at least one finding cites a source URL that actually exists in this run's corpus.
// This catches the observed failure mode where the agent returns schema-valid PLACEHOLDER
// output (summary "test summary", findings citing ["x"]) that passes !report but is junk.
const realUrls = new Set(allSources.map(s => s.url))
const synthOk = !!report
  && Array.isArray(report.findings) && report.findings.length > 0
  && typeof report.summary === "string" && report.summary.trim().length >= 40
  && report.findings.some(f => f && Array.isArray(f.sources) && f.sources.some(u => realUrls.has(u)))

if (!synthOk) {
  // Synthesis null/empty/placeholder → emit the intact verified layer + a clear flag.
  return {
    question: QUESTION,
    synthesisDegraded: true,
    summary: "⚠ Synthesis failed or returned placeholder output — reconstruct the report from the verified layer below. "
      + confirmed.length + " confirmed / " + killed.length + " refuted claims are intact (full text, quotes, sources, votes).",
    findings: [],
    confirmed: confirmedOut,
    refuted: refutedOut,
    unadjudicated: unadjudicatedOut,
    sources: sourcesOut,
    stats: { ...baseStats, afterSynthesis: 0 },
  }
}

return {
  question: QUESTION,
  synthesisDegraded: false,
  ...report,
  confirmed: confirmedOut,   // raw verified layer ALWAYS travels with the synthesis, even on success
  refuted: refutedOut,
  unadjudicated: unadjudicatedOut,
  sources: sourcesOut,
  stats: { ...baseStats, afterSynthesis: report.findings.length },
}