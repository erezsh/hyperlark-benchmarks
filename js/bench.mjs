// JavaScript: Hyperlark (WASM) against peggy, chevrotain and nearley,
// against nearley and lezer on an ambiguous grammar, and against nearley on C
// read with no symbol table and on ATIS, an English grammar of 4,592 rules.
//
// Writes results/js.json. Each library is timed in a process of its own,
// which loads no other library: this one runs `node bench.mjs --library
// <name>` for each in turn and merges their rows. Every library's output is
// checked before it is timed: JSON against JSON.parse, calc and the ambiguous
// values against inputs/expected.json, and a parse tree against the text it
// parsed (in C and ATIS, against the grammar too). A library that disagrees or
// throws is not timed, and the run exits non-zero.
//
//   python3 tools/c.py && python3 tools/atis.py  # once: the C and ATIS files
//   node js/bench.mjs [out.json]
//
// HYPERLARK_JS=<dir> imports Hyperlark from that package directory instead of
// node_modules (to compare a local build with the published package).
import { spawnSync } from "node:child_process";
import { writeFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { isDeepStrictEqual } from "node:util";
import { EXPECTED, HERE, INPUTS, hlDir, hlPackage, LIBRARY, libraryOf, read, ROOT, version } from "./common.mjs";
import { jsonRows } from "./json_libs.mjs";
import { calcRows } from "./calc_libs.mjs";
import { ambigRows, isParseOf } from "./ambig_libs.mjs";
import { cRows, cWorkloads } from "./c_libs.mjs";
import { atisRows, atisWorkloads } from "./atis_libs.mjs";

const WARMUP = 5;
const RUNS = 25;
// Workloads that take seconds a run for some libraries, and their counts.
const SLOW_WORKLOADS = ["c", "atis", "atis_resolve"];
const SLOW_WARMUP = 1;
const SLOW_RUNS = 5;

// The libraries, each timed in a process of its own, in the order they run.
const LIBRARIES = ["JSON.parse", "hyperlark", "peggy", "chevrotain", "nearley", "lezer"];

// The wall time in seconds of each of `runs` calls after `warmup`.
function timed(fn, warmup, runs) {
  for (let i = 0; i < warmup; i++) fn();
  const times = [];
  for (let i = 0; i < runs; i++) {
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
  // Each line is its own reference: the result must be a parse of it.
  ambig_resolve: { targets: ambigLines, expected: ambigLines, same: isParseOf },
  ...cWorkloads,
  ...atisWorkloads,
};

const rows = [];
const failed = [];

// A row of the library under test; the rows of other libraries are skipped.
function bench(workload, lib, build) {
  if (libraryOf(lib) !== LIBRARY) return;
  const { targets, expected, same } = WORKLOADS[workload];
  let parse, bad;
  try {
    parse = build();
    const outs = targets.map((t) => parse(t));
    bad = outs.filter((v, i) => !same(v, expected[i])).length + Math.abs(outs.length - expected.length);
  } catch (e) {
    failed.push(`${workload}/${lib}: raised ${e}`);
    console.error(`${workload.padEnd(13)} ${lib.padEnd(26)} RAISED, not timed`);
    return;
  }
  if (bad) {
    failed.push(`${workload}/${lib}: ${bad} of ${expected.length} results differ from the reference`);
    console.error(`${workload.padEnd(13)} ${lib.padEnd(26)} WRONG RESULT, not timed`);
    return;
  }
  const slow = SLOW_WORKLOADS.includes(workload);
  const samples = timed(() => {
    for (const t of targets) KEPT = parse(t);
  }, slow ? SLOW_WARMUP : WARMUP, slow ? SLOW_RUNS : RUNS);
  const sorted = [...samples].sort((a, b) => a - b);
  const bytes = targets.reduce((a, t) => a + Buffer.byteLength(t, "utf8"), 0);
  rows.push({
    workload, lib, metric: "parse", bytes, targets: targets.length,
    best_s: sorted[0], median_s: median(sorted), samples_s: samples,
  });
  console.error(`${workload.padEnd(13)} ${lib.padEnd(26)} ${(sorted[0] * 1e3).toFixed(3).padStart(9)} ms`);
}

// A library's process: its rows and failures go to stdout as JSON, progress
// to stderr.
function runLibrary() {
  jsonRows(bench);
  calcRows(bench);
  ambigRows(bench);
  cRows(bench);
  atisRows(bench);
  // One read of the values the timed loops kept, so no store to KEPT is dead.
  console.error(`kept a ${typeof KEPT}`);
  console.log(JSON.stringify({ rows, failed }));
}

// Runs each library's process, then writes their rows to js.json.
function runAll() {
  for (const library of LIBRARIES) {
    const child = spawnSync(process.execPath, [...process.execArgv, fileURLToPath(import.meta.url), "--library", library], {
      stdio: ["ignore", "pipe", "inherit"],
      encoding: "utf8",
      maxBuffer: 1 << 30,
    });
    if (child.error) {
      failed.push(`${library}: its process did not run (${child.error.message})`);
      continue;
    }
    if (child.status !== 0) {
      failed.push(`${library}: its process exited with ${child.status ?? child.signal}`);
      continue;
    }
    try {
      const got = JSON.parse(child.stdout);
      failed.push(...got.failed);
      rows.push(...got.rows);
    } catch (e) {
      failed.push(`${library}: its process printed something other than its rows (${e.message})`);
    }
  }
  const out = process.argv[2] ?? path.join(ROOT, "results/js.json");
  mkdirSync(path.dirname(out), { recursive: true });
  const dirty = process.env.HARNESS_DIRTY;
  writeFileSync(out, JSON.stringify({
    schema: 1,
    // run.sh records the harness's commit once, for every leg.
    harness_commit: process.env.HARNESS_COMMIT ?? null,
    harness_dirty: dirty === "true" ? true : dirty === "false" ? false : null,
    hyperlark: [{ name: hlPackage.name, version: hlPackage.version, from: hyperlarkFrom() }],
    versions: { peggy: version("peggy"), chevrotain: version("chevrotain"), nearley: version("nearley"), "@lezer/lr": version("@lezer/lr"), "@lezer/generator": version("@lezer/generator") },
    runtime: `Node ${process.version}`,
    method: { warmup: WARMUP, runs: RUNS, slow_workloads: SLOW_WORKLOADS, slow_warmup: SLOW_WARMUP, slow_runs: SLOW_RUNS },
    failed,
    rows,
  }, null, 1) + "\n");
  console.log(`wrote ${out}`);
  if (failed.length) {
    console.error("FAILED:\n  " + failed.join("\n  "));
    process.exitCode = 1;
  }
}

if (LIBRARY === null) runAll();
else runLibrary();
