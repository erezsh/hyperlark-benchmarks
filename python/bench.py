#!/usr/bin/env python3
"""Python: Hyperlark against Lark, lark-cython, sly and parsimonious.

Writes results/python.json. Every library's output is checked before it is
timed: against inputs/expected.json, and in the build table Hyperlark's trees
against Lark's and lark-cython's. A library that disagrees or raises is not
timed, and the run exits non-zero.

    uv run --project python --frozen python python/bench.py
"""
import importlib.metadata as md
import json
import os
import pathlib
import platform
import re
import sys
import sysconfig

# run.sh runs this with `python -I`, which leaves the script's own directory
# off sys.path; the workload modules are beside it.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import builds  # noqa: E402
import calc_libs  # noqa: E402
import json_libs  # noqa: E402
from common import BUILD_RUNS, BUILD_WARMUP, PARSE_RUNS, PARSE_WARMUP, ROOT, row, same, timed  # noqa: E402

WORKLOADS = (json_libs.workload, calc_libs.workload)


def run_comparators(failed):
    rows = []
    for workload, targets, expected, libs in (w() for w in WORKLOADS):
        for lib, build in libs:
            try:
                parse = build()
                outs = [parse(t) for t in targets]
                bad = sum(not same(o, e) for o, e in zip(outs, expected)) + abs(len(outs) - len(expected))
            except Exception as e:  # noqa: BLE001 (a library's failure, recorded)
                failed.append(f"{workload}/{lib}: raised {type(e).__name__}: {e}")
                print(f"{workload:5} {lib:17} RAISED, not timed")
                continue
            if bad:
                failed.append(f"{workload}/{lib}: {bad} of {len(expected)} results differ from inputs/expected.json")
                print(f"{workload:5} {lib:17} WRONG RESULT, not timed")
                continue

            def run(parse=parse, targets=targets):
                for t in targets:
                    parse(t)

            rows.append(row(workload, lib, "parse", targets, timed(run, PARSE_WARMUP, PARSE_RUNS)))
            print(f"{workload:5} {lib:17} {rows[-1]['best_s'] * 1e3:9.3f} ms")
    return rows


def installed_from(dist):
    """Where the installed package came from: the file or URL in its PEP 610
    record; without one, an index install, which run.sh makes from uv.lock, so
    `pypi` when uv.lock names PyPI as the package's source."""
    direct = md.distribution(dist).read_text("direct_url.json")
    if direct:
        return json.loads(direct).get("url", "?")
    lock = (ROOT / "python" / "uv.lock").read_text(encoding="utf-8")
    entry = re.search(rf'\[\[package\]\]\nname = "{dist}"\nversion = "[^"]*"\nsource = {{ registry = "([^"]*)" }}', lock)
    return "pypi" if entry and entry[1] == "https://pypi.org/simple" else "index"


def main():
    if sys.version_info[:2] != (3, 14) or sysconfig.get_config_var("Py_GIL_DISABLED"):
        sys.exit(f"needs CPython 3.14 with the GIL, not {sys.version.split()[0]} "
                 f"({'free-threaded' if sysconfig.get_config_var('Py_GIL_DISABLED') else 'GIL'}): uv 0.10.0 or later")
    failed = []
    rows = run_comparators(failed) + builds.run_builds(failed)
    out = {
        "schema": 1,
        # run.sh records the harness's commit once, for every leg.
        "harness_commit": os.environ.get("HARNESS_COMMIT"),
        "harness_dirty": {"true": True, "false": False}.get(os.environ.get("HARNESS_DIRTY", "")),
        "hyperlark": [{"name": "hyperlark", "version": md.version("hyperlark"), "from": installed_from("hyperlark")}],
        "versions": {name: md.version(name) for name in ("lark", "lark-cython", "sly", "parsimonious")},
        "runtime": f"CPython {platform.python_version()}",
        "method": {"warmup": PARSE_WARMUP, "runs": PARSE_RUNS, "build_warmup": BUILD_WARMUP, "build_runs": BUILD_RUNS},
        "failed": failed,
        "rows": rows,
    }
    dest = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "python.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {dest}")
    if failed:
        sys.exit("FAILED:\n  " + "\n  ".join(failed))


if __name__ == "__main__":
    main()
