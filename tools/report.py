#!/usr/bin/env python3
"""Turn a results directory into REPORT.md: tools/report.py [results dir]"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LEGS = {"python": "Python", "js": "JavaScript (WASM)", "rust": "Rust", "rust-source": "Rust, built from Hyperlark Source"}
# Rows that call hyperlark-core, which the public crate doesn't expose.
CORE_ONLY = "hyperlark-core-"
CORE_NOTE = ("\\* Calls hyperlark-core directly: `parse_fold` with an `RpnFold` whose sink dispatches on token "
             "and rule ids. The public `hyperlark` crate doesn't have this API.")
WORKLOADS = {
    "json": "JSON, 134 KB, structure-heavy",
    "calc": "calc, 720 expressions (85 KB), one parse each",
    "scan": "JSON, 1 MB of long strings",
    "ambig": "ambiguous sums and products, 12 lines with 4 to 9 operators, every parse's value",
    "ambig_resolve": "the same ambiguous lines, one parse each, chosen by the parser",
    "c": "C with no symbol table, 337 top-level declarations of tree-sitter's lexer.c, one parse each, chosen by the parser",
    "atis": "ATIS, an English grammar of 4,592 rules, 10 sentences, every parse as a tree of its own",
    "atis_resolve": "the same ATIS sentences, one parse each, chosen by the parser",
}


def ms(seconds):
    return f"{seconds * 1e3:.2f}"


def method(m):
    text = f"best of {m['runs']} after {m['warmup']} warm-up runs"
    if "build_runs" in m:
        text += (f"; construction, and a new parser's first pass over the input, best of {m['build_runs']} "
                 f"after {m['build_warmup']}, in one process and as the first parser of a new process (cold)")
    if m.get("slow_workloads"):
        text += f"; {', '.join(m['slow_workloads'])}, best of {m['slow_runs']} after {m['slow_warmup']}"
    return text


def build_workloads(rows):
    """The workloads that time building a parser: those with `construct` rows."""
    return sorted({r["workload"] for r in rows if r["metric"] == "construct"})


def parse_tables(rows, skip):
    out = []
    by = {}
    for r in rows:
        if r["metric"] == "parse" and r["workload"] not in skip:
            by.setdefault(r["workload"], []).append(r)
    for workload, group in by.items():
        group.sort(key=lambda r: r["best_s"])
        ref = next((r["best_s"] for r in group if r["lib"] == "hyperlark"), None)
        out += [f"\n**{WORKLOADS.get(workload, workload)}**\n", "| library | ms | vs Hyperlark |", "|---|--:|--:|"]
        for r in group:
            rel = f"{r['best_s'] / ref:.2f}×" if ref else ""
            name = f"**{r['lib']}**" if r["lib"].startswith("hyperlark") else r["lib"]
            if r["lib"].startswith(CORE_ONLY):
                name += "\\*"
            out.append(f"| {name} | {ms(r['best_s'])} | {rel} |")
        if any(r["lib"].startswith(CORE_ONLY) for r in group):
            out += ["", CORE_NOTE]
    return out


def build_table(rows, workloads):
    best = {(r["workload"], r["lib"], r["metric"]): r["best_s"] for r in rows}
    out = ["", "**Building an LALR parser** (ms)", "",
           "| input | library | build | build + first pass | cold build | cold build + first pass | warm parse |",
           "|---|---|--:|--:|--:|--:|--:|"]
    for w in workloads:
        libs = sorted({lib for (wl, lib, m) in best if (wl, m) == (w, "construct")}, key=lambda lib: (lib != "hyperlark", lib))
        for lib in libs:
            name = f"**{lib}**" if lib.startswith("hyperlark") else lib
            cells = [best[(w, lib, m)] for m in ("construct", "first_use", "cold_construct", "cold_first_use", "parse")]
            out.append(f"| {w} | {name} | " + " | ".join(ms(t) for t in cells) + " |")
    return out


def load(results, name):
    path = results / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def report(results):
    lines = ["# Results", ""]
    machine = load(results, "machine")
    if machine:
        lines.append(f"{machine['cpu']} ({machine['arch']}, {machine['cores']} cores), {machine['os']}, "
                     f"kernel {machine['kernel']}.")
        if machine.get("harness_changed"):
            lines.append("**The harness changed during this run**, so the figures may not all come from one "
                         "version of it. The run exited with an error, and a publication refuses it.")
    lines.append("Best of N warm runs; shorter is faster. "
                 "Every library's output was checked against the reference before it was timed.")
    # A publication names its legs, and each figure is the best over its runs.
    publication = load(results, "publication")
    wanted = publication["legs"] if publication else list(LEGS)
    if publication:
        runs = sum(1 for d in (results / "runs").iterdir() if d.is_dir())
        lines.append(f"Publication {publication['tag']}, {publication['date']}: each figure is the best over "
                     f"{runs} runs.")
    legs = {leg: load(results, leg) for leg in wanted}
    missing = [leg for leg, data in legs.items() if data is None]
    if missing:
        lines.append(f"No results from: {', '.join(missing)}.")
    for leg, data in legs.items():
        if data is None:
            continue
        ours = ", ".join(f"{h['name']} {h['version']} (from {h['from']})" for h in data["hyperlark"])
        others = ", ".join(f"{k} {v}" for k, v in data["versions"].items())
        lines += ["", f"## {LEGS[leg]}", "", "; ".join(filter(None, (ours, others, data["runtime"])))
                  + f". {method(data['method'])}."]
        builds = build_workloads(data["rows"])
        lines += parse_tables(data["rows"], set(builds))
        if builds:
            lines += build_table(data["rows"], builds)
    failed = [f"{leg}: {f}" for leg, data in legs.items() if data for f in data["failed"]]
    if failed:
        lines += ["", "## Failed checks", ""] + [f"- {f}" for f in failed]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    results = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results"
    (results / "REPORT.md").write_text(report(results), encoding="utf-8")
    print(f"wrote {results / 'REPORT.md'}")
