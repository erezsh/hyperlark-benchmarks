#!/usr/bin/env python3
"""Publish a set of runs as published/<tag>/, or check a publication.

    tools/publish.py <tag> <run dir> <run dir> <run dir> ...   # check, write, commit, tag
    tools/publish.py --check <tag>                             # at the tag: check and rebuild

A tag names the Hyperlark release that was measured, `v0.1.0-beta.4`, with
`-2`, `-3`, ... for a later publication of the same release. See README.md,
"Publishing results".
"""
import datetime
import json
import math
import pathlib
import re
import shutil
import statistics
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import report  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLISHED = ROOT / "published"
# The legs every publication has.
REQUIRED_LEGS = ("python", "js", "rust", "rust-source")
# Where each leg's Hyperlark packages must come from, as the leg records it:
# a registry, or for rust-source a Hyperlark Source checkout at the release's tag.
FROM = {"python": "pypi", "js": "npm", "rust": "crates.io", "rust-source": "Hyperlark Source v{release}"}
# Each leg's tables, as (workload, metric), and the libraries in each: a leg's
# file must hold exactly these rows. A harness change that stops writing a
# table or a library's row, or adds one, fails here until this list says so.
BUILD_METRICS = ("construct", "first_parse", "first_use", "cold_construct", "cold_first_parse", "cold_first_use")
BUILDS = ("json_medium", "calc_medium", "escaped_medium", "python_medium")
TABLES = {
    "python": {(w, "parse"): ("hyperlark", "hyperlark-earley", "lark", "lark-cython", "lark-earley", "sly",
                              "parsimonious") for w in ("json", "calc")}
              # ambig.lark. spark-parser chooses one parse, so it has no ambig row.
              | {("ambig", "parse"): ("hyperlark", "lark", "parglare", "nltk"),
                 ("ambig_resolve", "parse"): ("hyperlark", "lark", "parglare", "spark-parser", "nltk")}
              # C (tools/c.py).
              | {("c", "parse"): ("hyperlark", "lark", "parglare", "spark-parser", "nltk")}
              # ATIS (tools/atis.py). parglare's tables for it don't build in ten minutes.
              | {("atis", "parse"): ("hyperlark", "lark", "nltk"),
                 ("atis_resolve", "parse"): ("hyperlark", "lark", "spark-parser", "nltk")}
              # lark-cython takes no postlex, so python_medium (an Indenter) has no lark-cython row.
              | {(w, m): ("hyperlark", "lark") + (("lark-cython",) if w != "python_medium" else ())
                 for w in BUILDS for m in (*BUILD_METRICS, "parse")},
    "js": {
        ("json", "parse"): ("JSON.parse", "hyperlark", "hyperlark-tree", "hyperlark-earley", "peggy", "chevrotain"),
        ("scan", "parse"): ("JSON.parse", "hyperlark", "hyperlark-tree", "peggy", "chevrotain"),
        ("calc", "parse"): ("hyperlark", "hyperlark-tree", "hyperlark-earley", "hyperlark-earley-basic",
                            "hyperlark-earley-complete", "peggy", "chevrotain", "nearley-scannerless", "nearley"),
        ("ambig", "parse"): ("hyperlark", "nearley"),
        # lezer returns one parse, so it has no ambig row.
        ("ambig_resolve", "parse"): ("hyperlark", "nearley", "lezer"),
        # lezer would need every conflict of these grammars marked by hand.
        ("c", "parse"): ("hyperlark", "nearley"),
        ("atis", "parse"): ("hyperlark", "nearley"),
        ("atis_resolve", "parse"): ("hyperlark", "nearley"),
    },
    "rust": {
        ("json", "parse"): ("hyperlark", "hyperlark-tree", "hyperlark-earley", "pest", "nom", "chumsky", "tree-sitter",
                            "lalrpop-builtin-lexer", "lalrpop-logos-lexer"),
        ("calc", "parse"): ("hyperlark", "hyperlark-tree", "hyperlark-earley", "nom", "lalrpop-builtin-lexer",
                            "lalrpop-logos-lexer"),
        ("ambig", "parse"): ("hyperlark", "bnf", "rustemo"),
        # tree-sitter returns one parse, and santiago misses some parses, so
        # neither has an ambig row, nor santiago an atis row.
        ("ambig_resolve", "parse"): ("hyperlark", "bnf", "rustemo", "tree-sitter", "santiago"),
        # tree-sitter would need every conflict of these grammars declared by
        # hand. rustemo's generator doesn't finish ATIS's tables in twenty
        # minutes.
        ("c", "parse"): ("hyperlark", "bnf", "rustemo", "santiago"),
        ("atis", "parse"): ("hyperlark", "bnf"),
        ("atis_resolve", "parse"): ("hyperlark", "bnf", "santiago"),
    },
    # Hyperlark's rows only, and hyperlark-core's.
    "rust-source": {(w, "parse"): ("hyperlark", "hyperlark-tree", "hyperlark-earley", "hyperlark-core-fold")
                    for w in ("json", "calc")}
                   | {(w, "parse"): ("hyperlark",) for w in ("ambig", "ambig_resolve", "c", "atis", "atis_resolve")},
}
MIN_RUNS = 3
# The most that a library's time relative to Hyperlark's, in one table, may
# vary between the runs (largest over smallest).
TOLERANCE = 1.25
# machine.json fields that describe one run, not the machine.
RUN_STATE = ("load_start", "load_end", "harness_changed")
TAG = re.compile(r"v\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?")


def fail(*problems):
    sys.exit("publish.py: " + "\n  ".join(problems))


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if r.returncode:
        raise GitError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


class GitError(Exception):
    pass


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    path.write_text(text, encoding="utf-8")


def tag_parts(tag):
    """(release, publication number), or None if tag names no publication: a
    trailing `-<digits>` numbers a later publication, from 2, so
    `v0.1.0-beta.4-2` -> ("0.1.0-beta.4", 2)."""
    m = re.fullmatch(r"(.*?)(?:-(\d+))?", tag[1:])
    if not TAG.fullmatch(tag) or (m[2] and (m[2].startswith("0") or int(m[2]) < 2)):
        return None
    return m[1], int(m[2] or 1)


def parse_tag(tag):
    parts = tag_parts(tag)
    if parts is None:
        fail(f"{tag!r} is not a tag like v0.1.0-beta.4, or v0.1.0-beta.4-2 for a later publication")
    return parts


def pep440(version):
    """`0.1.0-beta.3` -> `0.1.0b3`, the spelling PyPI gives the same release."""
    return re.sub(r"-(alpha|beta|rc)\.(\d+)$", lambda m: {"alpha": "a", "beta": "b", "rc": "rc"}[m[1]] + m[2], version)


def read_runs(dirs, legs):
    """Each run's machine.json and the given legs' files (None when missing)."""
    out = []
    for d in map(pathlib.Path, dirs):
        names = ("machine", *legs)
        out.append({n: json.loads(read(d / f"{n}.json")) if (d / f"{n}.json").exists() else None
                    for n in names})
    return out


def check_runs(runs, tag, legs, commit):
    """Reasons this set of runs can't be published, as a list: the checks of
    each run first, then, if those pass, the checks across the runs."""
    release, _ = parse_tag(tag)
    problems = []
    if len(runs) < MIN_RUNS:
        problems.append(f"{len(runs)} runs; a publication needs at least {MIN_RUNS}")
    for n, run in enumerate(runs, 1):
        machine = run["machine"]
        if machine is None:
            problems.append(f"run {n}: no machine.json")
        elif machine.get("harness_changed") is not False:
            problems.append(f"run {n}: the harness changed during the run, or the run didn't finish")
        for leg in legs:
            data = run[leg]
            if data is None:
                problems.append(f"run {n}: no {leg}.json")
                continue
            where = f"run {n} {leg}"
            if data.get("schema") != 1:
                problems.append(f"{where}: schema {data.get('schema')}, not 1")
                continue
            problems += [f"{where}: failed: {f}" for f in data["failed"]]
            if data["harness_commit"] != commit:
                problems.append(f"{where}: made at {data['harness_commit']}, not at {commit}")
            if data["harness_dirty"] is not False:
                problems.append(f"{where}: harness_dirty is {data['harness_dirty']}")
            if not data["hyperlark"]:
                problems.append(f"{where}: records no Hyperlark package")
            want = pep440(release) if leg == "python" else release
            for h in data["hyperlark"]:
                if h["from"] != FROM[leg].format(release=release):
                    problems.append(f"{where}: {h['name']} came from {h['from']}, not {FROM[leg].format(release=release)}")
                if h["version"] != want:
                    problems.append(f"{where}: {h['name']} is {h['version']}, not {want}")
            problems += check_rows(where, leg, data)
    if problems:
        return problems
    first = runs[0]
    for n, run in enumerate(runs[1:], 2):
        identity = lambda m: {k: v for k, v in m.items() if k not in RUN_STATE}  # noqa: E731
        if identity(run["machine"]) != identity(first["machine"]):
            problems.append(f"run {n}: a different machine from run 1")
        for leg in legs:
            a, b = ({k: v for k, v in r[leg].items() if k != "rows"} for r in (first, run))
            if a != b:
                problems.append(f"run {n} {leg}: {sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))} "
                                "differ from run 1")
    for leg in legs:
        samples = [json.dumps([r["samples_s"] for r in run[leg]["rows"]]) for run in runs]
        if len(set(samples)) < len(samples):
            problems.append(f"{leg}: two runs have the same samples")
        problems += check_spread(leg, [run[leg]["rows"] for run in runs])
    return problems


def check_rows(where, leg, data):
    """Each row is one timed cell, its best time the least of its samples, and
    the leg's cells are exactly those of TABLES."""
    problems = []
    method = data["method"]
    cells = set()
    for r in data["rows"]:
        cell = (r["workload"], r["metric"], r["lib"])
        if cell in cells:
            problems.append(f"{where}: {'/'.join(cell)} appears twice")
        cells.add(cell)
        count = method["build_runs"] if r["metric"] in BUILD_METRICS else \
            method["slow_runs"] if r["workload"] in method.get("slow_workloads", ()) else method["runs"]
        samples = r.get("samples_s") or []
        if len(samples) != count or not all(0 < x < math.inf for x in samples) or r["best_s"] != min(samples) or \
                r["median_s"] != statistics.median(samples):
            problems.append(f"{where}: {'/'.join(cell)}: best_s, median_s or samples_s don't agree "
                            f"with each other or with {count} runs")
    want = {(w, m, lib) for (w, m), libs in TABLES[leg].items() for lib in libs}
    problems += [f"{where}: no {'/'.join(c)} row" for c in sorted(want - cells)]
    problems += [f"{where}: a {'/'.join(c)} row, which TABLES doesn't list" for c in sorted(cells - want)]
    return problems


def check_spread(leg, runs_rows):
    """Libraries whose time relative to Hyperlark's varies between the runs by
    more than TOLERANCE. Every run has the same cells (check_rows)."""
    problems = []
    tables = [{(r["workload"], r["metric"], r["lib"]): r["best_s"] for r in rows} for rows in runs_rows]
    for cell in sorted(tables[0]):
        workload, metric, lib = cell
        ratios = [t[cell] / t[(workload, metric, "hyperlark")] for t in tables]
        if max(ratios) / min(ratios) > TOLERANCE:
            problems.append(f"{leg} {workload}/{metric}/{lib}: its time relative to Hyperlark's varies "
                            f"{max(ratios) / min(ratios):.2f}x between the runs (tolerance {TOLERANCE}x)")
    return problems


def merged(runs, legs):
    """The files of published/<tag>/ other than publication.json, REPORT.md and
    runs/: name -> text. Each row's time is its cell's best over the runs."""
    out = {}
    for leg in legs:
        header = {k: v for k, v in runs[0][leg].items() if k != "rows"}
        best = {}
        for run in runs:
            for r in run[leg]["rows"]:
                key = (r["workload"], r["lib"], r["metric"])
                best[key] = min(best.get(key, float("inf")), r["best_s"])
        rows = [{"workload": r["workload"], "lib": r["lib"], "metric": r["metric"], "bytes": r["bytes"],
                 "targets": r["targets"], "best_s": best[(r["workload"], r["lib"], r["metric"])]}
                for r in runs[0][leg]["rows"]]
        out[f"{leg}.json"] = json.dumps({**header, "rows": rows}, indent=1) + "\n"
    machine = {k: v for k, v in runs[0]["machine"].items() if k not in RUN_STATE}
    out["machine.json"] = json.dumps(machine, indent=1) + "\n"
    return out


def same_release(tag):
    """The directories under published/ that hold a publication of tag's release."""
    release, _ = parse_tag(tag)
    if not PUBLISHED.exists():
        return []
    return [d for d in PUBLISHED.iterdir() if d.is_dir() and (tag_parts(d.name) or (None,))[0] == release]


def published_numbers(tag):
    """The publication numbers of tag's release, from its tags and directories."""
    release, _ = parse_tag(tag)
    names = {d.name for d in same_release(tag)} | set(git("tag", "--list", f"v{release}*").split())
    return {parts[1] for parts in map(tag_parts, names) if parts and parts[0] == release}


def iso_date(text):
    """Whether text is a date written YYYY-MM-DD."""
    try:
        return datetime.date.fromisoformat(text).isoformat() == text
    except (TypeError, ValueError):
        return False


def outside_published(base, commit):
    """The paths that commit changed outside published/, since base."""
    return [p for p in git("diff", "--name-only", "--no-renames", base, commit).splitlines()
            if not p.startswith("published/")]


def publish(tag, dirs):
    _, number = parse_tag(tag)
    if git("status", "--porcelain", "--untracked-files=normal"):
        fail("the tree has changes; publish from a clean checkout of the commit the runs ran at")
    if subprocess.run(["git", "-C", str(ROOT), "symbolic-ref", "-q", "HEAD"], capture_output=True).returncode:
        fail("HEAD is detached; publish from a branch, so the publication commit can be pushed")
    if len({pathlib.Path(d).resolve() for d in dirs}) < len(dirs):
        fail("a run directory is given twice")
    dest = PUBLISHED / tag
    if dest.exists() or git("tag", "--list", tag):
        fail(f"{tag} is already published")
    if any(n >= number for n in published_numbers(tag)):
        fail(f"a publication of this release numbered {number} or later exists; number this one higher")
    older = same_release(tag)
    head = git("rev-parse", "HEAD")
    runs = read_runs(dirs, REQUIRED_LEGS)
    problems = check_runs(runs, tag, REQUIRED_LEGS, head)
    if problems:
        fail("not published:", *problems)
    try:
        dest.mkdir(parents=True)
        for n, d in enumerate(map(pathlib.Path, dirs), 1):
            (dest / "runs" / str(n)).mkdir(parents=True)
            for name in ("machine", *REQUIRED_LEGS):
                shutil.copy(d / f"{name}.json", dest / "runs" / str(n) / f"{name}.json")
        for name, text in merged(runs, REQUIRED_LEGS).items():
            write(dest / name, text)
        publication = {"schema": 1, "tag": tag, "date": datetime.date.today().isoformat(),
                       "legs": list(REQUIRED_LEGS)}
        write(dest / "publication.json", json.dumps(publication, indent=1) + "\n")
        write(dest / "REPORT.md", report.report(dest))
        for d in older:
            git("rm", "-r", "--quiet", str(d.relative_to(ROOT)))
        git("add", str(dest.relative_to(ROOT)))
        git("commit", "--quiet", "-m", f"published/{tag}: Hyperlark {parse_tag(tag)[0]}", "--", "published")
    except Exception as e:  # noqa: BLE001 (any failure leaves published/ as it was)
        # Put published/ back as HEAD has it; nothing else is touched.
        subprocess.run(["git", "-C", str(ROOT), "reset", "-q", "HEAD", "--", "published"], capture_output=True)
        for d in older:
            subprocess.run(["git", "-C", str(ROOT), "checkout", "-q", "HEAD", "--", str(d.relative_to(ROOT))],
                           capture_output=True)
        shutil.rmtree(dest, ignore_errors=True)
        fail(f"not published: {type(e).__name__}: {e}", "published/ is as it was")
    # Another session's git command may have moved HEAD or staged other files
    # in the meantime; the publication commit must hold published/ only.
    commit = git("rev-parse", "HEAD")
    stray = outside_published(head, commit)
    if git("rev-parse", f"{commit}^") != head or stray:
        fail(f"the commit at HEAD is not {tag}'s alone (HEAD moved, or it also changes {stray}); "
             "it is not tagged. Look at `git log -2 --stat`, undo it, and publish again")
    try:
        git("tag", tag, commit)
    except GitError as e:
        fail(f"committed, but not tagged: {e}", f"tag it with: git tag {tag} {commit}")
    branch = git("symbolic-ref", "--short", "HEAD")
    print(f"published {dest.relative_to(ROOT)}, committed and tagged {tag}. Push both:")
    print(f"  git push origin {branch} {tag}")


def check(tag):
    """At a publication's tag: check its runs again, and rebuild its merged
    files and REPORT.md from them."""
    parse_tag(tag)
    if not git("tag", "--list", tag):
        fail(f"no tag {tag}")
    if git("rev-parse", "HEAD") != git("rev-parse", f"{tag}^{{commit}}"):
        fail(f"--check {tag} is valid at that tag only; check it out first")
    if git("status", "--porcelain", "--untracked-files=normal"):
        fail("the tree has changes; --check reads the committed files")
    try:
        parent = git("rev-parse", f"{tag}^")
    except GitError:
        fail(f"the commit before {tag} is missing (a shallow clone?); fetch it, e.g. with --depth 2")
    dest = PUBLISHED / tag
    if not (dest / "publication.json").is_file():
        fail(f"{tag}'s commit has no {(dest / 'publication.json').relative_to(ROOT)}: it is not a publication")
    publication = json.loads(read(dest / "publication.json"))
    problems = []
    if set(publication) != {"schema", "tag", "date", "legs"} or type(publication["schema"]) is not int or \
            publication != {**publication, "schema": 1, "tag": tag, "legs": list(REQUIRED_LEGS)} or \
            not iso_date(publication["date"]):
        problems.append(f"publication.json doesn't hold schema 1, {tag}, a date and the legs {list(REQUIRED_LEGS)}")
    stray = outside_published(parent, tag)
    if stray:
        problems.append(f"{tag}'s commit also changes {stray}: the runs didn't run that harness")
    run_dirs = sorted((dest / "runs").iterdir(), key=lambda d: (len(d.name), d.name)) if (dest / "runs").is_dir() else []
    files = {p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}
    want = {"publication.json", "REPORT.md", "machine.json", *(f"{leg}.json" for leg in REQUIRED_LEGS)}
    want |= {f"runs/{d.name}/{n}.json" for d in run_dirs for n in ("machine", *REQUIRED_LEGS)}
    if files != want or [d.name for d in run_dirs] != [str(n) for n in range(1, len(run_dirs) + 1)]:
        problems.append(f"the files under {dest.relative_to(ROOT)} are not a publication's: "
                        f"{sorted(files ^ want) or [d.name for d in run_dirs]}")
    if problems:
        fail(f"{tag} does not check:", *problems)
    runs = read_runs(run_dirs, REQUIRED_LEGS)
    problems = check_runs(runs, tag, REQUIRED_LEGS, parent)
    if not problems:
        for name, text in merged(runs, REQUIRED_LEGS).items():
            if read(dest / name) != text:
                problems.append(f"{name} is not what runs/ give")
        if read(dest / "REPORT.md") != report.report(dest):
            problems.append("REPORT.md is not what the merged files give")
    if problems:
        fail(f"{tag} does not check:", *problems)
    print(f"{tag}: its runs pass, and the merged files and REPORT.md are what they give")


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if len(args) == 2 and args[0] == "--check":
            check(args[1])
        elif len(args) >= 2 and not args[0].startswith("-"):
            publish(args[0], args[1:])
        else:
            sys.exit(__doc__)
    except GitError as e:
        fail(str(e))
