#!/usr/bin/env python3
"""Compare two sets of runs, cell by cell.

    tools/compare.py --base A1 A2 ... --new B1 B2 ... [--limit 1.10]
    tools/compare.py --ratios --base published/<tag> --new results

Each argument is a results directory, or a publication's directory. A cell
(leg, workload, metric, library) takes its best time over the runs of its
side.

Without --ratios, for two builds on one machine: the table gives new / base,
and the script exits non-zero when a Hyperlark cell is slower than `--limit`
times its base, when a Hyperlark cell is missing from one side, or when a run
on either side lists a library under `failed`. In both modes it stops first if
the runs on one side don't all hold the same cells.

With --ratios, for a run on another machine: each library's time relative to
Hyperlark's in the same table, on both sides, and any failed checks. It
applies no limit, because ratios differ between CPUs too.
"""
import argparse
import json
import pathlib

LEGS = ("python", "js", "rust", "rust-source")


def stop(message, problems):
    """Exit with message, then the failed checks found so far."""
    raise SystemExit("\n".join([message, *problems]))


def cells(dirs, problems):
    """Each cell's best time over dirs. Every run must hold the same cells: a
    run without one would otherwise leave it to the side's other runs."""
    runs = {}
    for d in dirs:
        held = [leg for leg in LEGS if (pathlib.Path(d) / f"{leg}.json").exists()]
        if not held:
            stop(f"{d}: no {', '.join(f'{leg}.json' for leg in LEGS)}", problems)
        times = {}
        for leg in held:
            path = pathlib.Path(d) / f"{leg}.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            problems += [f"{path}: {f}" for f in data["failed"]]
            for r in data["rows"]:
                times[(leg, r["workload"], r["metric"], r["lib"])] = r["best_s"]
        runs[d] = times
    every = set().union(*runs.values())
    for cell in sorted(every):
        missing = [d for d, times in runs.items() if cell not in times]
        if missing:
            stop(f"{'/'.join(cell)} is missing from {', '.join(missing)}: every run on a side must hold the same cells",
                 problems)
    return {cell: min(times[cell] for times in runs.values()) for cell in every}


def ratios(best):
    """Each cell's time over Hyperlark's in the same table (leg, workload, metric)."""
    out = {}
    for (leg, workload, metric, lib), t in best.items():
        ref = best.get((leg, workload, metric, "hyperlark"))
        if ref:
            out[(leg, workload, metric, lib)] = t / ref
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", nargs="+", required=True)
    ap.add_argument("--new", nargs="+", required=True)
    ap.add_argument("--limit", type=float, default=1.10)
    ap.add_argument("--ratios", action="store_true")
    args = ap.parse_args()
    problems = []
    base, new = cells(args.base, problems), cells(args.new, problems)
    for side, found in (("base", base), ("new", new)):
        if not found:
            stop(f"no results under the {side} directories", problems)
    if args.ratios:
        rb, rn = ratios(base), ratios(new)
        print("| leg | workload | metric | library | base vs Hyperlark | new vs Hyperlark |")
        print("|---|---|---|---|--:|--:|")
        for c in sorted(rb.keys() | rn.keys()):
            show = lambda r: f"{r[c]:.2f}×" if c in r else "-"  # noqa: E731
            print(f"| {c[0]} | {c[1]} | {c[2]} | {c[3]} | {show(rb)} | {show(rn)} |")
        for p in problems:
            print(f"failed: {p}")
        return
    for side, ours, other in (("new", new, base), ("base", base, new)):
        problems += [f"no {side} result for {'/'.join(c)}" for c in sorted(other.keys() - ours.keys())
                     if c[3].startswith("hyperlark")]
    if not base.keys() & new.keys():
        problems.append("the two sides share no cells")
    over = []
    print("| leg | workload | metric | library | base ms | new ms | new / base |")
    print("|---|---|---|---|--:|--:|--:|")
    for cell in sorted(base.keys() & new.keys()):
        ratio = new[cell] / base[cell]
        mark = ""
        if cell[3].startswith("hyperlark") and ratio > args.limit:
            mark = " **over**"
            over.append(cell)
        print(f"| {cell[0]} | {cell[1]} | {cell[2]} | {cell[3]} | {base[cell] * 1e3:.3f} | "
              f"{new[cell] * 1e3:.3f} | {ratio:.3f}{mark} |")
    if over:
        problems.append(f"{len(over)} Hyperlark cells are over {args.limit:.2f}x their base")
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    main()
