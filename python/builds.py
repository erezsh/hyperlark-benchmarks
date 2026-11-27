"""The build table: building an LALR parser, Hyperlark against Lark and
lark-cython, on the medium inputs, and the first pass and warm parses on it."""
import gc
import pathlib
import time

import hyperlark
import lark
import lark_cython
from hyperlark.indenter import Indenter as HlIndenter
from lark.indenter import Indenter as LarkIndenter

from common import BUILD_RUNS, BUILD_WARMUP, GRAMMARS, INPUTS, PARSE_RUNS, PARSE_WARMUP, read, row, timed


class HlPyIndenter(HlIndenter):
    NL_type = "_NEWLINE"
    OPEN_PAREN_types = ["LPAR", "LSQB", "LBRACE"]
    CLOSE_PAREN_types = ["RPAR", "RSQB", "RBRACE"]
    INDENT_type = "_INDENT"
    DEDENT_type = "_DEDENT"
    tab_len = 8


class LarkPyIndenter(LarkIndenter):
    NL_type = HlPyIndenter.NL_type
    OPEN_PAREN_types = HlPyIndenter.OPEN_PAREN_types
    CLOSE_PAREN_types = HlPyIndenter.CLOSE_PAREN_types
    INDENT_type = HlPyIndenter.INDENT_type
    DEDENT_type = HlPyIndenter.DEDENT_type
    tab_len = 8


BUILDS = [
    ("json", "json.lark", "json_medium.json", False),
    ("calc", "calc.lark", "calc_medium.txt", True),
    ("escaped", "escaped.lark", "escaped_medium.txt", False),
    ("python", "python.lark", "python_medium.py", False),
]


def shape(node):
    """Rule names, token types and token values: what two trees must share.
    `value`, not str(): lark-cython's tokens are not str."""
    if hasattr(node, "children"):
        return (str(node.data), [shape(c) for c in node.children])
    if hasattr(node, "type"):
        return (node.type, node.value)
    return repr(node)


def build_one(mod, indenter, source, name, **options):
    kw = {"parser": "lalr", **options}
    if name == "python":
        kw.update(postlex=indenter(), start="file_input")
    return lambda: mod.Lark(source, **kw)


# The call that returns the whole tree. Hyperlark's parse() returns a lazy
# tree, whose nodes are built as they are read, so Hyperlark's side calls
# parse_eager(), which builds them all, as Lark's parse() does.
TREE_CALL = {"hyperlark": "parse_eager", "lark": "parse", "lark-cython": "parse"}


def run_builds(failed):
    """Rows for building an LALR parser, Hyperlark against Lark: each build
    input is a workload of its own (json_medium, ...), and each row's metric
    is `construct`, `first_parse` (a new parser's first pass over the input:
    one parse, or one per line for calc), `first_use` (the two together, on
    the same parser) or `parse` (warm). Each parse builds the
    whole tree (TREE_CALL)."""
    rows = []
    for name, grammar, infile, per_line in BUILDS:
        workload = pathlib.Path(infile).stem
        source = read(GRAMMARS / grammar)
        text = read(INPUTS / infile)
        targets = [ln for ln in text.splitlines() if ln.strip()] if per_line else [text]
        sides = [("hyperlark", hyperlark, HlPyIndenter, {}), ("lark", lark, LarkPyIndenter, {})]
        # lark-cython takes no postlex, so it has no row for python.lark's Indenter.
        if name != "python":
            sides.append(("lark-cython", lark, LarkPyIndenter, {"_plugins": lark_cython.plugins}))
        builds = {side: build_one(mod, indenter, source, name, **options) for side, mod, indenter, options in sides}
        # Checked before it is timed: every side builds the same trees.
        try:
            trees = {side: [shape(getattr(build(), TREE_CALL[side])(t)) for t in targets]
                     for side, build in builds.items()}
        except Exception as e:  # noqa: BLE001 (a library's failure, recorded)
            failed.append(f"{workload}/build: raised {type(e).__name__}: {e}")
            print(f"{workload:14} RAISED, not timed")
            continue
        if any(tree != trees["hyperlark"] for tree in trees.values()):
            failed.append(f"{workload}/build: {', '.join(trees)} did not all build the same trees")
            print(f"{workload:14} DIFFERENT TREES, not timed")
            continue
        for side, build in builds.items():

            def run(p, targets=targets, call=TREE_CALL[side]):
                parse = getattr(p, call)
                for t in targets:
                    parse(t)

            # Each new parser times its construction, its first pass over the
            # input (Hyperlark builds its lexers during its first parse) and
            # the two together, so first_use is one parser's whole cost, not
            # the sum of two bests. BUILD_RUNS new parsers, after BUILD_WARMUP.
            # The previous parser and its garbage are freed before each one,
            # outside the timing.
            times = {"construct": [], "first_parse": [], "first_use": []}
            for i in range(BUILD_WARMUP + BUILD_RUNS):
                p = None
                gc.collect()
                t0 = time.perf_counter()
                p = build()
                t1 = time.perf_counter()
                run(p)
                t2 = time.perf_counter()
                if i >= BUILD_WARMUP:
                    times["construct"].append(t1 - t0)
                    times["first_parse"].append(t2 - t1)
                    times["first_use"].append(t2 - t0)
            rows += [row(workload, side, metric, targets, samples) for metric, samples in times.items()]
            rows.append(row(workload, side, "parse", targets, timed(lambda p=p: run(p), PARSE_WARMUP, PARSE_RUNS)))
        best = {r["lib"]: r["best_s"] for r in rows if (r["workload"], r["metric"]) == (workload, "construct")}
        print(f"{workload:14} construct", "  ".join(f"{side} {best[side] * 1e3:8.3f} ms" for side in builds))
    return rows
