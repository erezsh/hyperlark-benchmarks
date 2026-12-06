#!/usr/bin/env python3
"""Python: Hyperlark against Lark, lark-cython, sly and parsimonious, and
Hyperlark's Earley against Lark's, parglare, spark-parser and NLTK on an
ambiguous grammar, on C read with no symbol table, and on ATIS, an English
grammar of 4,592 rules.

Writes results/python.json. Each library is timed in a process of its own,
which imports no other library (lark-cython's imports the Lark it plugs into):
this one runs `bench.py --library <name>` for each in turn and merges their
rows. Every library's output is checked before it is timed: against
inputs/expected.json (in ambig_resolve, against the line it parsed; in c and
the atis workloads, against the grammar and the text it parsed), and in the
build table Hyperlark's trees against Lark's and lark-cython's (in this
process). A library that disagrees or raises is not timed, and the run exits
non-zero.

    python3 tools/c.py && python3 tools/atis.py  # once: the C and ATIS files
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

import ambig_libs  # noqa: E402
import atis_libs  # noqa: E402
import builds  # noqa: E402
import c_libs  # noqa: E402
import calc_libs  # noqa: E402
import json_libs  # noqa: E402
from common import (BUILD_RUNS, BUILD_WARMUP, PARSE_RUNS, PARSE_WARMUP, ROOT, SLOW_RUNS, SLOW_WARMUP,  # noqa: E402
                    SLOW_WORKLOADS, rerun, row, timed)

WORKLOADS = (json_libs.workload, calc_libs.workload, ambig_libs.every_parse_workload, ambig_libs.resolve_workload,
             c_libs.workload, atis_libs.every_parse_workload, atis_libs.resolve_workload)

# The libraries, each timed in a process of its own, in the order they run.
LIBRARIES = ("hyperlark", "lark", "lark-cython", "sly", "parsimonious", "parglare", "spark-parser", "nltk")


def library(lib):
    """A row's library: `hyperlark-earley` is Hyperlark's, `lark-earley` Lark's.
    The ambiguous workloads' rows, which are Earley's, are `hyperlark` and `lark`."""
    return lib.removesuffix("-earley")


def run_comparators(name, failed):
    """The workloads' rows of library `name`."""
    rows = []
    for workload, targets, expected, agrees, libs in (w() for w in WORKLOADS):
        for lib, build in libs:
            if library(lib) != name:
                continue
            try:
                parse = build()
                outs = [parse(t) for t in targets]
                bad = sum(not agrees(o, e) for o, e in zip(outs, expected)) + abs(len(outs) - len(expected))
            # spark-parser raises SystemExit on a syntax error.
            except (Exception, SystemExit) as e:  # noqa: BLE001 (a library's failure, recorded)
                failed.append(f"{workload}/{lib}: raised {type(e).__name__}: {e}")
                print(f"{workload:13} {lib:17} RAISED, not timed", file=sys.stderr)
                continue
            if bad:
                failed.append(f"{workload}/{lib}: {bad} of {len(expected)} results differ from the reference")
                print(f"{workload:13} {lib:17} WRONG RESULT, not timed", file=sys.stderr)
                continue

            def run(parse=parse, targets=targets):
                for t in targets:
                    parse(t)

            counts = (SLOW_WARMUP, SLOW_RUNS) if workload in SLOW_WORKLOADS else (PARSE_WARMUP, PARSE_RUNS)
            rows.append(row(workload, lib, "parse", targets, timed(run, *counts)))
            print(f"{workload:13} {lib:17} {rows[-1]['best_s'] * 1e3:9.3f} ms", file=sys.stderr)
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


def version_of(dist):
    """The installed version, or for a package installed from git (its PEP 610
    record) the branch and commit, since a version string can stay the same
    across commits."""
    direct = md.distribution(dist).read_text("direct_url.json")
    vcs = json.loads(direct).get("vcs_info") if direct else None
    if not vcs:
        return md.version(dist)
    # PEP 610 records the branch only if the URL names one.
    return " at ".join(filter(None, (vcs.get("requested_revision"), vcs["commit_id"][:7])))


def reply(result):
    """The end of a process that this script starts (--cold, --library):
    what `result()` returns goes to stdout as JSON. What a library prints
    itself (spark-parser's syntax errors) goes to stderr, so stdout holds
    only the JSON."""
    out, sys.stdout = sys.stdout, sys.stderr
    print(json.dumps(result()), file=out)


def main():
    if sys.version_info[:2] != (3, 14) or sysconfig.get_config_var("Py_GIL_DISABLED"):
        sys.exit(f"needs CPython 3.14 with the GIL, not {sys.version.split()[0]} "
                 f"({'free-threaded' if sysconfig.get_config_var('Py_GIL_DISABLED') else 'GIL'}): uv 0.10.0 or later")
    if sys.argv[1:2] == ["--cold"]:
        # A new process for one cold build (builds.cold_build): its times.
        reply(lambda: builds.cold_build(*sys.argv[2:4]))
        return
    if sys.argv[1:2] == ["--library"]:
        # A library's process: its rows and failures, and its progress on
        # stderr. The rest of argv names the build workloads on which every
        # library built the same trees.
        name, agreed = sys.argv[2], sys.argv[3:]
        failed = []
        reply(lambda: {"rows": run_comparators(name, failed) + builds.run_builds(name, agreed), "failed": failed})
        return
    failed = []
    agreed = builds.check_builds(failed)
    rows = []
    for name in LIBRARIES:
        try:
            # The same copies that check_builds compared.
            child = rerun("--library", name, *agreed)
        except OSError as e:
            failed.append(f"{name}: its process did not run ({e})")
            continue
        if child.returncode:
            failed.append(f"{name}: its process exited with {child.returncode}")
            continue
        try:
            got = json.loads(child.stdout)
            failed += got["failed"]
            rows += got["rows"]
        except (ValueError, TypeError, KeyError) as e:
            failed.append(f"{name}: its process printed something other than its rows ({type(e).__name__}: {e})")
    out = {
        "schema": 1,
        # run.sh records the harness's commit once, for every leg.
        "harness_commit": os.environ.get("HARNESS_COMMIT"),
        "harness_dirty": {"true": True, "false": False}.get(os.environ.get("HARNESS_DIRTY", "")),
        "hyperlark": [{"name": "hyperlark", "version": md.version("hyperlark"), "from": installed_from("hyperlark")}],
        "versions": {name: version_of(name) for name in ("lark", "lark-cython", "sly", "parsimonious", "parglare", "spark-parser", "nltk")},
        "runtime": f"CPython {platform.python_version()}",
        "method": {"warmup": PARSE_WARMUP, "runs": PARSE_RUNS, "build_warmup": BUILD_WARMUP, "build_runs": BUILD_RUNS,
                   "slow_workloads": list(SLOW_WORKLOADS), "slow_warmup": SLOW_WARMUP, "slow_runs": SLOW_RUNS},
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
