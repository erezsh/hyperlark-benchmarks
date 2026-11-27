// JavaScript: Hyperlark (WASM) against peggy, chevrotain and nearley.
//
// Writes results/js.json. Every library's output is checked before it is
// timed: JSON against JSON.parse, calc and the ambiguous values against
// inputs/expected.json. A library
// that disagrees or throws is not timed, and the run exits non-zero.
//
//   node js/bench.mjs [out.json]
//
// HYPERLARK_JS=<dir> imports Hyperlark from that package directory instead of
// node_modules (to compare a local build with the published package).
import { writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { isDeepStrictEqual } from "node:util";
import { EXPECTED, HERE, INPUTS, hlDir, hlPackage, read, ROOT, version } from "./common.mjs";
import { jsonRows } from "./json_libs.mjs";
import { calcRows } from "./calc_libs.mjs";
import { ambigRows } from "./ambig_libs.mjs";

const WARMUP = 5;
const RUNS = 25;

// The wall time in seconds of each of RUNS calls after WARMUP.
function timed(fn) {
  for (let i = 0; i < WARMUP; i++) fn();
  const times = [];
  for (let i = 0; i < RUNS; i++) {
    const t0 = performance.now();
    fn();
    times.push((performance.now() - t0) / 1000);
  }
  return times;
}

// The median of sorted values: the middle one, or the mean of the two middle ones.
const median = (s) => (s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2);

// Where Hyperlark was loaded from: the directory HYPERLARK_JS names, or what
// npm recorded when it installed the package.
function hyperlarkFrom() {
  if (process.env.HYPERLARK_JS) return hlDir;
  const lock = JSON.parse(read(path.join(HERE, "node_modules/.package-lock.json")));
  const resolved = lock.packages["node_modules/@hyperlark/hyperlark"]?.resolved ?? "?";
  return resolved.startsWith("https://registry.npmjs.org/") ? "npm" : resolved;
}

// The timed loop keeps each value that a parse returns, so no engine can skip
// building it. Reading the value back would add the same time to every row
// and narrow the ratios between them.
let KEPT;

// Exactly the same float (NaN equals NaN, -0 differs from 0): every library
// and the reference do the same IEEE operations in the same order.
const exact = Object.is;

const jsonText = read(path.join(INPUTS, "json_large.json"));
const scanText = read(path.join(INPUTS, "json_scan.json"));
const calcLines = read(path.join(INPUTS, "calc_large.txt")).split("\n").filter((l) => l.trim());
const ambigLines = read(path.join(INPUTS, "ambig.txt")).split("\n").filter((l) => l.trim());
const WORKLOADS = {
  json: { targets: [jsonText], expected: [JSON.parse(jsonText)], same: isDeepStrictEqual },
  calc: { targets: calcLines, expected: EXPECTED["calc_large.txt"].answers.map(Number), same: exact },
  scan: { targets: [scanText], expected: [JSON.parse(scanText)], same: isDeepStrictEqual },
  ambig: { targets: ambigLines, expected: EXPECTED["ambig.txt"].values, same: isDeepStrictEqual },
};

const rows = [];
const failed = [];

function bench(workload, lib, build) {
  const { targets, expected, same } = WORKLOADS[workload];
  let parse, outs;
  try {
    parse = build();
    outs = targets.map((t) => parse(t));
  } catch (e) {
    failed.push(`${workload}/${lib}: raised ${e}`);
    console.log(`${workload.padEnd(5)} ${lib.padEnd(26)} RAISED, not timed`);
    return;
  }
  const bad = outs.filter((v, i) => !same(v, expected[i])).length + Math.abs(outs.length - expected.length);
  if (bad) {
    failed.push(`${workload}/${lib}: ${bad} of ${expected.length} results differ from the reference`);
    console.log(`${workload.padEnd(5)} ${lib.padEnd(26)} WRONG RESULT, not timed`);
    return;
  }
  const samples = timed(() => {
    for (const t of targets) KEPT = parse(t);
  });
  const sorted = [...samples].sort((a, b) => a - b);
  const bytes = targets.reduce((a, t) => a + Buffer.byteLength(t, "utf8"), 0);
  rows.push({
    workload, lib, metric: "parse", bytes, targets: targets.length,
    best_s: sorted[0], median_s: median(sorted), samples_s: samples,
  });
  console.log(`${workload.padEnd(5)} ${lib.padEnd(26)} ${(sorted[0] * 1e3).toFixed(3).padStart(9)} ms`);
}

jsonRows(bench);
calcRows(bench);
ambigRows(bench);

const out = process.argv[2] ?? path.join(ROOT, "results/js.json");
mkdirSync(path.dirname(out), { recursive: true });
const dirty = process.env.HARNESS_DIRTY;
writeFileSync(out, JSON.stringify({
  schema: 1,
  // run.sh records the harness's commit once, for every leg.
  harness_commit: process.env.HARNESS_COMMIT ?? null,
  harness_dirty: dirty === "true" ? true : dirty === "false" ? false : null,
  hyperlark: [{ name: hlPackage.name, version: hlPackage.version, from: hyperlarkFrom() }],
  versions: { peggy: version("peggy"), chevrotain: version("chevrotain"), nearley: version("nearley") },
  runtime: `Node ${process.version}`,
  method: { warmup: WARMUP, runs: RUNS },
  failed,
  rows,
}, null, 1) + "\n");
// One read of the values the timed loops kept, so no store to KEPT is dead.
console.log(`kept a ${typeof KEPT}`);
console.log(`wrote ${out}`);
if (failed.length) {
  console.error("FAILED:\n  " + failed.join("\n  "));
  process.exit(1);
}
