"""The build table: building an LALR parser, Hyperlark against Lark and
lark-cython, on the medium inputs, and the first pass and warm parses on it.
Each build is timed twice over: in a process that has already built one
parser, and as the first parser of a new process (cold)."""
import gc
import json
import pathlib
import sys
import time

from common import (BUILD_RUNS, BUILD_WARMUP, GRAMMARS, INPUTS, PARSE_RUNS, PARSE_WARMUP, cython_plugins, read,
                    rerun, row, timed)

BUILDS = [
    ("json", "json.lark", "json_medium.json", False),
    ("calc", "calc.lark", "calc_medium.txt", True),
    ("escaped", "escaped.lark", "escaped_medium.txt", False),
    ("python", "python.lark", "python_medium.py", False),
]


def sides(name):
    """The libraries in the build table of grammar `name`. lark-cython takes
    no postlex, so it has no row for python.lark's Indenter."""
    return ["hyperlark", "lark"] + (["lark-cython"] if name != "python" else [])


def inputs(infile, per_line):
    """The workload name of a build input, and its targets."""
    text = read(INPUTS / infile)
    targets = [ln for ln in text.splitlines() if ln.strip()] if per_line else [text]
    return pathlib.Path(infile).stem, targets


def shape(node):
    """Rule names, token types and token values: what two trees must share.
    `value`, not str(): lark-cython's tokens are not str."""
    if hasattr(node, "children"):
        return (str(node.data), [shape(c) for c in node.children])
    if hasattr(node, "type"):
        return (node.type, node.value)
    return repr(node)


def build_one(side, source, name):
    """A function that builds a new parser of `side`. The library is imported
    here, so a process loads only the library it times."""
    if side == "hyperlark":
        import hyperlark as mod
        from hyperlark.indenter import Indenter
    else:
        import lark as mod
        from lark.indenter import Indenter

    class PyIndenter(Indenter):
        NL_type = "_NEWLINE"
        OPEN_PAREN_types = ["LPAR", "LSQB", "LBRACE"]
        CLOSE_PAREN_types = ["RPAR", "RSQB", "RBRACE"]
        INDENT_type = "_INDENT"
        DEDENT_type = "_DEDENT"
        tab_len = 8

    kw = {"parser": "lalr", **(cython_plugins() if side == "lark-cython" else {})}
    if name == "python":
        kw.update(postlex=PyIndenter(), start="file_input")
    return lambda: mod.Lark(source, **kw)


# The call that returns the whole tree. Hyperlark's parse() returns a lazy
# tree, whose nodes are built as they are read, so Hyperlark's side calls
# parse_eager(), which builds them all, as Lark's parse() does.
TREE_CALL = {"hyperlark": "parse_eager", "lark": "parse", "lark-cython": "parse"}


def first_use(side, build, targets):
    """One new parser of `side`: the seconds of its construction, of its first
    pass over `targets`, and of the two together."""
    parse_call = TREE_CALL[side]
    t0 = time.perf_counter()
    p = build()
    t1 = time.perf_counter()
    parse = getattr(p, parse_call)
    for t in targets:
        parse(t)
    t2 = time.perf_counter()
    return {"construct": t1 - t0, "first_parse": t2 - t1, "first_use": t2 - t0}


def cold_build(side, workload):
    """Run in a new process (`bench.py --cold`): the first parser that the
    process builds, timed as first_use() times one. The library is imported,
    and the grammar and input read, before the timing starts."""
    for name, grammar, infile, per_line in BUILDS:
        if inputs(infile, per_line)[0] == workload:
            build = build_one(side, read(GRAMMARS / grammar), name)
            return first_use(side, build, inputs(infile, per_line)[1])
    raise ValueError(f"no build workload {workload}")


def check_builds(failed):
    """The build workloads on which every side builds the same trees. The
    sides are compared in one process, before any of them is timed."""
    agreed = []
    for name, grammar, infile, per_line in BUILDS:
        workload, targets = inputs(infile, per_line)
        source = read(GRAMMARS / grammar)
        try:
            trees = {side: [shape(getattr(build_one(side, source, name)(), TREE_CALL[side])(t)) for t in targets]
                     for side in sides(name)}
        except Exception as e:  # noqa: BLE001 (a library's failure, recorded)
            failed.append(f"{workload}/build: raised {type(e).__name__}: {e}")
            print(f"{workload:14} RAISED, not timed", file=sys.stderr)
            continue
        if any(tree != trees["hyperlark"] for tree in trees.values()):
            failed.append(f"{workload}/build: {', '.join(trees)} did not all build the same trees")
            print(f"{workload:14} DIFFERENT TREES, not timed", file=sys.stderr)
            continue
        agreed.append(workload)
    return agreed


def run_builds(side, agreed):
    """Rows for building an LALR parser of `side` on each workload in
    `agreed`: each build input is a workload of its own (json_medium, ...),
    and each row's metric is `construct`, `first_parse` (a new parser's first
    pass over the input: one parse, or one per line for calc), `first_use`
    (the two together, on the same parser), `parse` (warm), or one of
    `cold_construct`, `cold_first_parse` and `cold_first_use`, the first three
    for the first parser of a new process. Each parse builds the whole tree
    (TREE_CALL)."""
    rows = []
    for name, grammar, infile, per_line in BUILDS:
        workload, targets = inputs(infile, per_line)
        if workload not in agreed or side not in sides(name):
            continue
        build = build_one(side, read(GRAMMARS / grammar), name)

        def run(p, targets=targets, call=TREE_CALL[side]):
            parse = getattr(p, call)
            for t in targets:
                parse(t)

        # Each new parser times its construction, its first pass over the
        # input (both libraries build their lexers' scanners during the first
        # parse) and the two together, so first_use is one parser's whole
        # cost, not the sum of two bests. BUILD_RUNS new parsers, after
        # BUILD_WARMUP. The previous parser and its garbage are freed before
        # each one, outside the timing.
        times = {}
        for i in range(BUILD_WARMUP + BUILD_RUNS):
            gc.collect()
            one = first_use(side, build, targets)
            if i >= BUILD_WARMUP:
                for metric, t in one.items():
                    times.setdefault(metric, []).append(t)
        # The same, as the first parser of a new process each time: BUILD_RUNS
        # processes, after BUILD_WARMUP.
        for i in range(BUILD_WARMUP + BUILD_RUNS):
            child = rerun("--cold", side, workload)
            if child.returncode:
                raise RuntimeError(f"{workload}: a cold build of {side} exited with {child.returncode}")
            if i >= BUILD_WARMUP:
                for metric, t in json.loads(child.stdout).items():
                    times.setdefault(f"cold_{metric}", []).append(t)
        rows += [row(workload, side, metric, targets, samples) for metric, samples in times.items()]
        p = build()
        rows.append(row(workload, side, "parse", targets, timed(lambda p=p: run(p), PARSE_WARMUP, PARSE_RUNS)))
        print(f"{workload:14} {side:17} construct {min(times['construct']) * 1e3:8.3f} ms", file=sys.stderr)
    return rows
