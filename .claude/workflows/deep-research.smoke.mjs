// Smoke test for deep-research.js: runs the script body with stubbed agents and
// asserts the lite tier + tri-bucket verify tally (confirmed / killed / unadjudicated)
// and the two disk checkpoints. Run: node .claude/workflows/deep-research.smoke.mjs
import { readFileSync } from "fs";
import { strict as assert } from "assert";
import { dirname, join } from "path";
import { fileURLToPath } from "url";

const src = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "deep-research.js"), "utf8")
  .replace(/^export const meta/m, "const meta");

const ckpts = [];
const agent = async (prompt, opts = {}) => {
  const label = opts.label || "";
  if (label === "scope") return {
    question: "q", summary: "s",
    angles: [{ label: "a1", query: "q1" }, { label: "a2", query: "q2" }, { label: "a3", query: "q3" }],
  };
  if (label.startsWith("search:")) {
    const n = label.slice(-1);
    return { results: [{ url: `https://ex.com/${n}`, title: `t${n}`, relevance: "high" }] };
  }
  if (label.startsWith("fetch:")) {
    const n = prompt.match(/ex\.com\/(\d)/)[1];
    return { sourceQuality: "secondary", claims: [{ claim: `CLAIM-${n}`, quote: `quote ${n}`, importance: "central" }] };
  }
  if (/^v\d+:/.test(label)) {  // 3 votes per claim in BOTH tiers
    if (label.includes("CLAIM-2")) return null;                                  // all abstain → unadjudicated
    if (label.includes("CLAIM-3")) return { refuted: true, evidence: "e", confidence: "high" };  // 0-3 → killed
    return { refuted: false, evidence: "e", confidence: "high" };                // 3-0 → confirmed
  }
  if (label.startsWith("ckpt:")) { ckpts.push({ name: label.slice(5), prompt }); return "ok"; }
  if (label === "synthesize") return {
    summary: "A sufficiently long executive summary answering the research question in detail.",
    findings: [{ claim: "CLAIM-1", confidence: "high", sources: ["https://ex.com/1"], evidence: "e" }],
    caveats: "c",
  };
  throw new Error("unexpected agent label: " + label);
};
const pipeline = (items, ...stages) => Promise.all(items.map(async (it, i) => {
  let v = it;
  for (const s of stages) v = await s(v, it, i);
  return v;
}));
const parallel = (thunks) => Promise.all(thunks.map(t => t().catch(() => null)));

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const run = new AsyncFunction("agent", "pipeline", "parallel", "log", "phase", "args", "budget", "workflow", src);
const result = await run(agent, pipeline, parallel, () => {}, () => {}, { question: "test question", tier: "lite" }, { total: null }, null);

assert.equal(result.stats.tier, "lite");
assert.equal(result.confirmed.length, 1, "one confirmed claim");
assert.equal(result.refuted.length, 1, "one killed claim");
assert.equal(result.unadjudicated.length, 1, "abstained claim is unadjudicated, not refuted");
assert.equal(result.unadjudicated[0].claim, "CLAIM-2");
assert.deepEqual(ckpts.map(c => c.name), ["claims", "verified"], "both checkpoints fired");
assert.ok(ckpts[1].prompt.includes("CLAIM-2"), "verified checkpoint carries unadjudicated claims");
assert.equal(result.synthesisDegraded, false);
assert.equal(result.findings.length, 1);
console.log("SMOKE-OK: lite tier, tri-bucket tally, 2 checkpoints, synthesis accepted");

// Regression (QF 2026-07-14): args arriving as a JSON-encoded string must unwrap
// to {question, tier} instead of becoming a garbage question at default deep tier.
ckpts.length = 0;
const result2 = await run(agent, pipeline, parallel, () => {}, () => {},
  JSON.stringify({ question: "test question", tier: "lite" }), { total: null }, null);
assert.equal(result2.stats.tier, "lite", "stringified args: tier must be honored");
console.log("SMOKE-OK: JSON-string args unwrapped, lite tier honored");
