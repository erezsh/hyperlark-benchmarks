"""What the workloads whose results are parse trees share (c_libs, atis_libs).
Their files are in inputs/<name>/, written by tools/<name>.py: the grammar in
the form each library reads, and <name>.json, with the rules, the texts and
each text's tokens as [terminal, text] pairs. A tree is [rule, child, ...]
lists with [terminal, text] at the leaves.

`*_chosen` builds a function that returns the one parse of a text that the
library chooses, and `*_every` one that returns the list of all its parses,
one tree for each. Trees in that list can share subtrees.

Hyperlark and Lark use Earley with the basic lexer, on <name>.lark. With
`ambiguity="explicit"` the parses of a text share one tree, in which an
`_ambig` node holds the alternatives at one point, and a transformer builds
each parse from it. NLTK's Earley chart parser yields every tree, and
`nltk_chosen` takes the first. spark-parser's Earley parser returns one parse,
which it chooses by its own rule. NLTK and spark-parser read tokens, which
`tokens`, a function from a text to its [terminal, text] pairs, finds inside
the timed loop."""
import importlib
import itertools
import json

from common import INPUTS, every_parse_transformer, read


def data(name):
    return json.loads(read(INPUTS / name / f"{name}.json"))


def checker(d):
    """Whether a tree is a parse of a text: its root is the start symbol,
    each node and its children's symbols are a rule, and its leaves, read left
    to right, are the text's tokens."""
    rules = {(lhs, tuple(a)) for lhs, alts in d["rules"].items() for a in alts}
    tokens = {text: [tuple(t) for t in toks] for text, toks in d["texts"]}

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


def lark_parser(module, name, **options):
    mod = importlib.import_module(module)
    return mod, mod.Lark(read(INPUTS / name / f"{name}.lark"), parser="earley", lexer="basic", **options)


def lark_chosen(module, name):
    """The default, `ambiguity="resolve"`, leaves one parse."""
    mod, parser = lark_parser(module, name)

    class Lists(mod.Transformer):
        def __default__(self, data, children, meta):
            return [data, *children]

        def __default_token__(self, token):
            return [token.type, str(token)]

    lists = Lists()
    return lambda text: lists.transform(parser.parse(text))


def lark_every(module, name):
    _, parser = lark_parser(module, name, ambiguity="explicit")

    class Every(every_parse_transformer(module)):
        """A node becomes the list of its parses: one for each way to take a
        parse of each child."""
        def __default__(self, data, children, meta):
            return [[data, *kids] for kids in itertools.product(*children)]

        def __default_token__(self, token):
            return [[token.type, str(token)]]

        def _ambig(self, alternatives):
            return list(itertools.chain.from_iterable(alternatives))

    every = Every()
    return lambda text: every.transform(parser.parse(text))


def nltk_trees(name, tokens):
    """A function from a text to an iterator over its trees. NLTK's terminals
    are the terminals' names, so a tree's leaves take the tokens' text in
    order."""
    from nltk import CFG
    from nltk.parse.earleychart import EarleyChartParser

    parser = EarleyChartParser(CFG.fromstring(read(INPUTS / name / f"{name}.cfg")))

    def lists(t, texts):
        return [t.label(), *([k, next(texts)] if isinstance(k, str) else lists(k, texts) for k in t)]

    def trees(text):
        toks = tokens(text)
        return (lists(t, (x for _, x in toks)) for t in parser.parse([k for k, _ in toks]))

    return trees


def nltk_chosen(name, tokens):
    trees = nltk_trees(name, tokens)
    return lambda text: next(trees(text))


def nltk_every(name, tokens):
    trees = nltk_trees(name, tokens)
    return lambda text: list(trees(text))


def spark_chosen(d, tokens):
    """A rule method per alternative, which builds its symbol's list.
    spark-parser names a rule by its method, and chooses among ambiguous rules
    by those names, so each method has a name of its own."""
    from spark_parser import GenericParser
    from spark_parser.scanner import GenericToken

    leaf = lambda a: a if isinstance(a, list) else [a.kind, a.attr]
    methods = {}
    for lhs, alts in d["rules"].items():
        for i, alt in enumerate(alts):
            def rule(self, args, lhs=lhs):
                return [lhs, *map(leaf, args)]

            rule.__name__ = f"p_{lhs}_{i}"
            rule.__doc__ = f"{lhs} ::= {' '.join(alt)}"
            methods[rule.__name__] = rule
    start = d["start"]
    parser = type("Parser", (GenericParser,), {"__init__": lambda self: GenericParser.__init__(self, start), **methods})()
    return lambda text: parser.parse([GenericToken(kind=k, attr=t) for k, t in tokens(text)])
