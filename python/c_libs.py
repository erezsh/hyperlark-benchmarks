"""The C workload, on the grammar and declarations that tools/c.py writes to
inputs/c/: C read with no symbol table, so a typedef name is an identifier
and some declarations have more than one parse. `c` returns the one parse
of each top-level declaration that the library chooses. tree_libs builds the
trees, except parglare's.

parglare's GLR parser returns a forest, and actions build the lists over its
first tree. parglare's lexer would read some tokens as C doesn't (see
parglare_chosen), and NLTK and spark-parser read tokens too, so for these a
regular expression splits each declaration into its tokens, inside the timed
loop."""
import re

import tree_libs
from common import INPUTS, read

NAME = "c"


def scanner(d):
    """The tokens of a declaration, as (terminal, text) pairs: c.json's
    patterns and strings in one regular expression, longest strings first. A
    keyword is read as an identifier, then looked up."""
    terms = d["terminals"]
    words = {text: n for n, (kind, text) in terms.items() if kind == "string" and re.fullmatch(r"\w+", text)}
    others = sorted(((n, text) for n, (kind, text) in terms.items() if kind == "string" and text not in words),
                    key=lambda nt: -len(nt[1]))
    parts = [f"(?P<BLANK>{d['blank']})"]
    parts += [f"(?P<{n}>{terms[n][1]})" for n in ("STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER")]
    parts += [f"(?P<{n}>{re.escape(text)})" for n, text in others]
    regex = re.compile("|".join(parts))

    def tokens(text):
        out = []
        for m in regex.finditer(text):
            kind = m.lastgroup
            if kind == "BLANK":
                continue
            out.append((words.get(m[0], kind) if kind == "IDENTIFIER" else kind, m[0]))
        return out

    return tokens


def parglare_chosen(d):
    """The first tree of the forest that parglare's GLR parser makes for c.pg,
    through actions that build each node's list. It reads a list of
    `scanner`'s tokens: each terminal's recognizer takes the next token if it
    is that terminal. parglare's own lexer tries only the tokens that the
    parser expects at a point, so after `(length)` read as a cast it would
    take `&&` as two `&`; C's lexer takes the longest token wherever it is."""
    from parglare import GLRParser, Grammar

    def recognizer(name):
        return lambda tokens, at: tokens[at:at + 1] if at < len(tokens) and tokens[at][0] == name else None

    actions = {lhs: lambda _, nodes, lhs=lhs: [lhs, *nodes] for lhs in d["rules"]}
    actions |= {n: lambda _, value, n=n: [n, value[0][1]] for n in d["terminals"]}
    grammar = Grammar.from_string(read(INPUTS / NAME / "c.pg"), recognizers={n: recognizer(n) for n in d["terminals"]})
    parser, tokens = GLRParser(grammar, actions=actions, ws=None), scanner(d)
    return lambda text: parser.call_actions(parser.parse(tokens(text)).get_first_tree())


def workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function.
    Each declaration is its own reference."""
    d = tree_libs.data(NAME)
    declarations = [text for text, _ in d["texts"]]
    return ("c", declarations, declarations, tree_libs.checker(d), [
        ("hyperlark", lambda: tree_libs.lark_chosen("hyperlark", NAME)),
        ("lark", lambda: tree_libs.lark_chosen("lark", NAME)),
        ("parglare", lambda: parglare_chosen(d)),
        ("spark-parser", lambda: tree_libs.spark_chosen(d, scanner(d))),
        ("nltk", lambda: tree_libs.nltk_chosen(NAME, scanner(d))),
    ])
