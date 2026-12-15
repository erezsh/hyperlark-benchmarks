"""What every Python workload shares: the inputs, the timing, the row
format, and the two ways of running a Lark-API parser."""
import gc
import importlib
import json
import math
import pathlib
import statistics
import struct
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
INPUTS = ROOT / "inputs"
GRAMMARS = INPUTS / "grammars"
EXPECTED = json.loads((INPUTS / "expected.json").read_text(encoding="utf-8"))

PARSE_WARMUP, PARSE_RUNS = 5, 25
BUILD_WARMUP, BUILD_RUNS = 1, 5
# Workloads that take seconds a run for some libraries, and their counts.
SLOW_WORKLOADS = ("c", "atis", "atis_resolve")
SLOW_WARMUP, SLOW_RUNS = 1, 5


def rerun(*args):
    """Runs bench.py with `args` in a new process, started as this one was
    (run.sh's -I included), so it imports the same copies of the libraries.
    Returns the finished process, its stdout captured."""
    interpreter_options = sys.orig_argv[1:len(sys.orig_argv) - len(sys.argv)]
    bench = pathlib.Path(__file__).resolve().parent / "bench.py"
    return subprocess.run([sys.executable, *interpreter_options, str(bench), *args],
                          stdout=subprocess.PIPE, text=True, check=False)


def read(path):
    return pathlib.Path(path).read_text(encoding="utf-8")


def timed(fn, warmup, runs):
    """The wall time in seconds of each of `runs` calls after `warmup`.
    Collects garbage first, so a row doesn't pay for what earlier rows left."""
    gc.collect()
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return times


def row(workload, lib, metric, targets, samples):
    """One timed cell, in the format every leg writes."""
    return {"workload": workload, "lib": lib, "metric": metric,
            "bytes": sum(len(t.encode("utf-8")) for t in targets), "targets": len(targets),
            "best_s": min(samples), "median_s": statistics.median(samples), "samples_s": samples}


def fdiv(a, b):
    # IEEE division, as in Rust and JavaScript.
    if b == 0.0:
        return math.nan if a == 0.0 or math.isnan(a) else math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


def same(a, b):
    """Exactly the same float, or both NaN: every library and the reference do
    the same IEEE operations in the same order."""
    a, b = float(a), float(b)
    if math.isnan(a) or math.isnan(b):
        return math.isnan(a) and math.isnan(b)
    return struct.pack("<d", a) == struct.pack("<d", b)


def lalr(module, grammar, make_t, **options):
    # LALR computes the result during the parse: no tree is built. The module
    # is imported here, so a process loads only the library it times.
    mod = importlib.import_module(module)
    p = mod.Lark(read(GRAMMARS / grammar), parser="lalr", maybe_placeholders=False,
                 transformer=make_t(mod.Transformer)(), **options)
    return p.parse


def every_parse_transformer(module):
    """The library's transformer class for a tree that holds every parse
    (`ambiguity="explicit"`). The parses share subtrees in it, and
    `Transformer` goes below a shared node again for each path to it. This
    class replaces a node's children with their results, so it goes below
    each node once, as long as no callback returns a Tree or a Token: it
    would transform that result again."""
    return importlib.import_module(f"{module}.visitors").Transformer_InPlaceRecursive


def earley(module, grammar, make_t, **options):
    # Earley takes no embedded transformer: parse to a tree, then transform it.
    mod = importlib.import_module(module)
    p = mod.Lark(read(GRAMMARS / grammar), parser="earley", maybe_placeholders=False, **options)
    every = options.get("ambiguity") == "explicit"
    t = make_t(every_parse_transformer(module) if every else mod.Transformer)()
    return lambda text: t.transform(p.parse(text))


def cython_plugins():
    """The Lark options that make Lark use lark-cython."""
    import lark_cython

    return {"_plugins": lark_cython.plugins}


def sly_runner(lexer_cls, parser_cls):
    lx, ps = lexer_cls(), parser_cls()
    return lambda text: ps.parse(lx.tokenize(text))
