"""The C workload, on the grammar and declarations that tools/c.py writes to
inputs/c/: C read with no symbol table, so a typedef name is an identifier
and some declarations have more than one parse. `c` returns the one parse
of each top-level declaration that the library chooses, as [rule, child,
...] lists with [terminal, text] at the leaves, which must be a parse of
the declaration under the grammar.

Hyperlark and Lark use Earley with the basic lexer and the default
`ambiguity="resolve"`, on c.lark. parglare's GLR parser returns a forest,
and actions build the lists over its first tree. parglare's lexer would
read some tokens as C doesn't (see parglare_parser), NLTK's terminals are
whole tokens, and spark-parser reads tokens too, so for these a regular
expression splits each declaration into its tokens, inside the timed loop.
NLTK's Earley chart parser yields every tree, and the first is taken.
spark-parser's Earley parser chooses one parse by its own rule."""
import json
import re

from common import INPUTS, read

C = INPUTS / "c"


def data():
    return json.loads(read(C / "c.json"))


def declarations():
    return [text for text, _ in data()["declarations"]]


def checker():
    """Whether a tree is a parse of a declaration: its root is the start
    symbol, each node and its children's symbols are a rule, and its leaves,
    read left to right, are the declaration's tokens."""
    d = data()
    rules = {(lhs, tuple(a)) for lhs, alts in d["rules"].items() for a in alts}
    tokens = {text: [tuple(t) for t in toks] for text, toks in d["declarations"]}

    def is_parse(tree, text):
        seen = []

        def ok(node):
            if not isinstance(node, list) or len(node) < 2 or not isinstance(node[0], str):
                return False
            label, *kids = node
            if len(kids) == 1 and isinstance(kids[0], str):
                seen.append((label, kids[0]))
                return label not in d["rules"]
            return (all(isinstance(k, list) and k for k in kids)
                    and (label, tuple(k[0] for k in kids)) in rules and all(ok(k) for k in kids))

        return isinstance(tree, list) and tree[:1] == [d["start"]] and ok(tree) and seen == tokens[text]

    return is_parse


def scanner():
    """The tokens of a declaration, as (terminal, text) pairs: c.json's
    patterns and strings in one regular expression, longest strings first. A
    keyword is read as an identifier, then looked up."""
    d = data()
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


def lark_parser(module, **options):
    import importlib

    mod = importlib.import_module(module)
    return mod, mod.Lark(read(C / "c.lark"), parser="earley", lexer="basic", **options)


def lark_tree(module):
    mod, parser = lark_parser(module)

    class Lists(mod.Transformer):
        def __default__(self, data, children, meta):
            return [data, *children]

        def __default_token__(self, token):
            return [token.type, str(token)]

    lists = Lists()
    return lambda text: lists.transform(parser.parse(text))


def parglare_parser(actions=None):
    """parglare's GLR parser for c.pg, on a list of `scanner`'s tokens: each
    terminal's recognizer takes the next token if it is that terminal.
    parglare's own lexer tries only the tokens that the parser expects at a
    point, so after `(length)` read as a cast it would take `&&` as two `&`;
    C's lexer takes the longest token wherever it is."""
    from parglare import GLRParser, Grammar

    def recognizer(name):
        return lambda tokens, at: tokens[at:at + 1] if at < len(tokens) and tokens[at][0] == name else None

    terms = data()["terminals"]
    grammar = Grammar.from_string(read(C / "c.pg"), recognizers={n: recognizer(n) for n in terms})
    parser, tokens = GLRParser(grammar, actions=actions, ws=None), scanner()
    return parser, tokens


def parglare_first():
    """The first tree of parglare's forest, through actions that build each
    node's list."""
    d = data()
    actions = {lhs: lambda _, nodes, lhs=lhs: [lhs, *nodes] for lhs in d["rules"]}
    actions |= {n: lambda _, value, n=n: [n, value[0][1]] for n in d["terminals"]}
    parser, tokens = parglare_parser(actions)
    return lambda text: parser.call_actions(parser.parse(tokens(text)).get_first_tree())


def nltk_parser():
    from nltk import CFG
    from nltk.parse.earleychart import EarleyChartParser

    return EarleyChartParser(CFG.fromstring(read(C / "c.cfg")))


def nltk_lists(tree, tokens):
    """A tree's lists. Its leaves, the terminals, take the tokens' text in
    order."""
    it = iter(tokens)

    def lists(t):
        return [t.label(), *([k, next(it)[1]] if isinstance(k, str) else lists(k) for k in t)]

    return lists(tree)


def nltk_first():
    parser, tokens = nltk_parser(), scanner()

    def parse(text):
        toks = tokens(text)
        return nltk_lists(next(parser.parse([k for k, _ in toks])), toks)

    return parse


def spark_first():
    """spark-parser: the tokens of `scanner`, and a rule method per
    alternative, which builds its symbol's list. spark-parser names a rule by
    its method, and chooses among ambiguous rules by those names, so each
    method has a name of its own."""
    from spark_parser import GenericParser
    from spark_parser.scanner import GenericToken

    d = data()
    leaf = lambda a: a if isinstance(a, list) else [a.kind, a.attr]
    methods = {}
    for lhs, alts in d["rules"].items():
        for i, alt in enumerate(alts):
            def rule(self, args, lhs=lhs):
                return [lhs, *map(leaf, args)]

            rule.__name__ = f"p_{lhs}_{i}"
            rule.__doc__ = f"{lhs} ::= {' '.join(alt)}"
            methods[rule.__name__] = rule
    start, tokens = d["start"], scanner()
    parser = type("Parser", (GenericParser,), {"__init__": lambda self: GenericParser.__init__(self, start), **methods})()
    return lambda text: parser.parse([GenericToken(kind=k, attr=t) for k, t in tokens(text)])


def workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function.
    Each declaration is its own reference."""
    return ("c", declarations(), declarations(), checker(), [
        ("hyperlark", lambda: lark_tree("hyperlark")),
        ("lark", lambda: lark_tree("lark")),
        ("parglare", parglare_first),
        ("spark-parser", spark_first),
        ("nltk", nltk_first),
    ])
