#!/usr/bin/env python3
"""Write inputs/expected.json: the answer each benchmark must produce.

Computed with no parser under test: JSON through the standard library's
`json`, calc through the small evaluator below, and the ambiguous sums by
enumerating every way to bracket them. Before a library is timed, its calc
answers (every leg), its JSON digest (Python, Rust) and its ambiguous values
(JavaScript) are checked against this file.

    python3 tools/expected.py          # rewrite inputs/expected.json
    python3 tools/expected.py --check  # fail if it would change
"""
import json
import math
import pathlib
import re
import sys

INPUTS = pathlib.Path(__file__).resolve().parent.parent / "inputs"


class Members(list):
    """An object's members in order, a repeated key included (json_large.json
    repeats keys in 7 objects, and the digest counts every member)."""


def json_digest(value):
    """The sum of every number in a JSON value, each truncated to an integer."""
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return 0
    if isinstance(value, (int, float)):
        return math.trunc(value)
    if isinstance(value, Members):
        return sum(json_digest(v) for _, v in value)
    return sum(json_digest(v) for v in value)


def fdiv(a, b):
    # IEEE division, as Rust's and JavaScript's f64.
    if b == 0.0:
        return math.nan if a == 0.0 or math.isnan(a) else math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


# NUMBER is calc.lark's common.NUMBER: 1, 1., 1.5, .5, each with an optional exponent.
TOKEN = re.compile(r"\s*(?:((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|([A-Za-z_]\w*)|(\S))")


def calc(line):
    """calc.lark's meaning: + - * / left-associative, * / binding tighter,
    unary minus, parentheses, every variable 1.0, `NAME = sum` gives the sum."""
    toks = []
    for num, name, op in TOKEN.findall(line):
        toks.append(("n", float(num)) if num else ("v", name) if name else ("o", op))
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else (None, None)

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def atom():
        kind, val = take()
        if kind == "n":
            return val
        if kind == "v":
            return 1.0
        if (kind, val) == ("o", "-"):
            return -atom()
        if (kind, val) == ("o", "("):
            v = add()
            assert take() == ("o", ")"), line
            return v
        raise ValueError(f"unexpected {val!r} in {line!r}")

    def mul():
        v = atom()
        while peek() in (("o", "*"), ("o", "/")):
            op = take()[1]
            rhs = atom()
            v = v * rhs if op == "*" else fdiv(v, rhs)
        return v

    def add():
        v = mul()
        while peek() in (("o", "+"), ("o", "-")):
            op = take()[1]
            rhs = mul()
            v = v + rhs if op == "+" else v - rhs
        return v

    if len(toks) >= 2 and toks[0][0] == "v" and toks[1] == ("o", "="):
        pos = 2
    v = add()
    assert pos == len(toks), f"trailing input in {line!r}"
    return v


AMBIG_TOKEN = re.compile(r"\s*(?:(\d+)|([+*]))")


def ambig_values(line):
    """Every parse's value, sorted. ambig.lark has no precedence and no
    associativity, so each way to bracket the operators is one parse."""
    nums, ops = [], []
    for num, op in AMBIG_TOKEN.findall(line):
        if num:
            nums.append(int(num))
        else:
            ops.append(op)
    memo = {}

    def values(i, j):
        """The values of every bracketing of nums[i..j]."""
        if i == j:
            return [nums[i]]
        if (i, j) not in memo:
            memo[i, j] = [a + b if ops[k] == "+" else a * b
                          for k in range(i, j) for a in values(i, k) for b in values(k + 1, j)]
        return memo[i, j]

    return sorted(values(0, len(nums) - 1))


def number(x):
    # JSON has no infinity or NaN: write them as the strings that Python's
    # float(), JavaScript's Number() and Rust's f64::from_str all read.
    if math.isnan(x):
        return "NaN"
    return x if math.isfinite(x) else ("Infinity" if x > 0 else "-Infinity")


def main():
    out = {}
    value = json.loads((INPUTS / "json_large.json").read_text(encoding="utf-8"), object_pairs_hook=Members)
    out["json_large.json"] = {"digest": json_digest(value)}
    lines = [ln for ln in (INPUTS / "calc_large.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    out["calc_large.txt"] = {"answers": [number(calc(ln)) for ln in lines]}
    lines = [ln for ln in (INPUTS / "ambig.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
    out["ambig.txt"] = {"values": [ambig_values(ln) for ln in lines]}
    text = json.dumps(out, indent=1) + "\n"
    path = INPUTS / "expected.json"
    if "--check" in sys.argv:
        if path.read_text(encoding="utf-8") != text:
            sys.exit("inputs/expected.json is out of date: run tools/expected.py")
        return
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
