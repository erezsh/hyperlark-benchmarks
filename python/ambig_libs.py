"""The ambiguous workloads, on ambig.lark's language: its operators have no
precedence and no associativity, so each line of ambig.txt has one parse for
each way to bracket it. `ambig` returns the values of every parse of a line,
sorted. `ambig_resolve` returns the one parse that the library chooses, as
[operator, left, right] lists.

Which parse a library chooses among equal ones is up to it, so no reference
can name it: the check is that the result is one of the line's parses. On
every line, Hyperlark 0.1.0-beta.4 and Lark 1.3.1 choose the same one.

Hyperlark and Lark use Earley with their default lexer: `ambiguity="explicit"`
keeps every parse, and the default, `ambiguity="resolve"`, chooses one.
parglare's GLR parser returns a forest of every parse: `ambig` evaluates
the forest with parglare's `visitor`, combining the values of the
alternatives at each point as the `_ambig` transformer does, and
`ambig_resolve` runs the actions over the first tree. spark-parser's
Earley parser chooses one parse by its own rule (the shorter right-hand
side, then the rule method's name), so it has no `ambig` row. NLTK's Earley
chart parser yields every tree; `ambig_resolve` takes the first."""
import operator
import re

from common import EXPECTED, INPUTS, earley, read


def every_value(Transformer):
    """A tree with `_ambig` nodes to the values of all its parses."""

    class T(Transformer):
        def start(self, c):
            return c[0]

        def number(self, c):
            return [int(c[0])]

        def add(self, c):
            return [a + b for a in c[0] for b in c[1]]

        def mul(self, c):
            return [a * b for a in c[0] for b in c[1]]

        def _ambig(self, c):
            return [v for vs in c for v in vs]

    return T


def the_parse(Transformer):
    """A tree with no `_ambig` nodes to its bracketing."""

    class T(Transformer):
        def start(self, c):
            return c[0]

        def number(self, c):
            return int(c[0])

        def add(self, c):
            return ["+", c[0], c[1]]

        def mul(self, c):
            return ["*", c[0], c[1]]

    return T


def every_parse(module):
    parse = earley(module, "ambig.lark", every_value, ambiguity="explicit")
    return lambda text: sorted(parse(text))


def is_parse_of(tree, line):
    """Whether `tree` is a parse of `line`: its numbers and operators, read
    left to right, are the line's."""
    def flat(t):
        return [str(t)] if isinstance(t, int) else [*flat(t[1]), t[0], *flat(t[2])]

    return flat(tree) == re.findall(r"\d+|[+*]", line)


def parglare_parser(actions=None):
    """ambig.lark for parglare."""
    from parglare import GLRParser, Grammar

    grammar = Grammar.from_string(r"""
        E: E '+' E | E '*' E | INT;
        terminals
        INT: /\d+/;
    """)
    return GLRParser(grammar, actions=actions)


def parglare_every():
    """Every parse's value, from parglare's forest. A `Parent` holds the
    alternatives at one point of the parse, and parglare's `visitor`
    evaluates each node of the forest once, so each node's values combine
    its alternatives' values, as the `_ambig` transformer does for Hyperlark
    and Lark."""
    from parglare import visitor
    from parglare.glr import Parent

    def children(n):
        if isinstance(n, Parent):
            return iter(n.possibilities)
        return iter(n.children) if n.is_nonterm() else iter(())

    def values(n, sub, _depth):
        if isinstance(n, Parent):
            return [v for alternative in sub for v in alternative]
        if n.is_term():
            return [int(n.value)] if n.symbol.name == "INT" else []
        if len(sub) == 1:
            return sub[0]
        op = operator.add if n.production.prod_symbol_id == 0 else operator.mul
        return [op(a, b) for a in sub[0] for b in sub[2]]

    parser = parglare_parser()
    return lambda text: sorted(visitor(parser.parse(text).result, children, values))


def parglare_first():
    """The first tree of parglare's forest, through the grammar's actions,
    which build the bracketing."""
    parser = parglare_parser({
        "E": [lambda _, n: ["+", n[0], n[2]], lambda _, n: ["*", n[0], n[2]], lambda _, n: n[0]],
        "INT": lambda _, value: int(value),
    })
    return lambda text: parser.call_actions(parser.parse(text).get_first_tree())


def spark_parse():
    """spark-parser: a scanner for the tokens, and a parser whose rule
    methods build the bracketing."""
    from spark_parser import GenericParser
    from spark_parser.scanner import GenericScanner, GenericToken

    class Scanner(GenericScanner):
        def tokenize(self, text):
            self.tokens = []
            GenericScanner.tokenize(self, text)
            return self.tokens

        def t_whitespace(self, s):
            r"[ \t]+"

        def t_op(self, s):
            r"[+*]"
            self.tokens.append(GenericToken(kind=s, attr=s))

        def t_int(self, s):
            r"\d+"
            self.tokens.append(GenericToken(kind="INT", attr=s))

    class Parser(GenericParser):
        def __init__(self):
            GenericParser.__init__(self, "start")

        def p_start(self, args):
            " start ::= e "
            return args[0]

        def p_add(self, args):
            " e ::= e + e "
            return ["+", args[0], args[2]]

        def p_mul(self, args):
            " e ::= e * e "
            return ["*", args[0], args[2]]

        def p_int(self, args):
            " e ::= INT "
            return int(args[0].attr)

    scanner, parser = Scanner(), Parser()
    return lambda text: parser.parse(scanner.tokenize(text))


def nltk_parser():
    """NLTK's Earley chart parser. Its terminals are whole tokens, so a
    number is the token INT, and its value is read from the line."""
    from nltk import CFG
    from nltk.parse.earleychart import EarleyChartParser

    return EarleyChartParser(CFG.fromstring("""
        start -> e
        e -> e '+' e | e '*' e | 'INT'
    """))


def nltk_tokens(text):
    """The tokens of a line, and its numbers in order."""
    words = re.findall(r"\d+|[+*]", text)
    return ["INT" if w.isdigit() else w for w in words], [int(w) for w in words if w.isdigit()]


def nltk_value(tree, numbers):
    """A tree's value. Its INT leaves take the line's numbers in order."""
    it = iter(numbers)

    def value(t):
        kids = list(t) if not isinstance(t, str) else []
        if isinstance(t, str):
            return next(it)
        if len(kids) == 1:
            return value(kids[0])
        left, right = value(kids[0]), value(kids[2])
        return left + right if kids[1] == "+" else left * right

    return value(tree)


def nltk_bracketing(tree, numbers):
    it = iter(numbers)

    def parse(t):
        if isinstance(t, str):
            return next(it)
        kids = list(t)
        if len(kids) == 1:
            return parse(kids[0])
        left, right = parse(kids[0]), parse(kids[2])
        return [kids[1], left, right]

    return parse(tree)


def nltk_every(parser):
    def parse(text):
        tokens, numbers = nltk_tokens(text)
        return sorted(nltk_value(t, numbers) for t in parser.parse(tokens))

    return parse


def nltk_first(parser):
    def parse(text):
        tokens, numbers = nltk_tokens(text)
        return nltk_bracketing(next(parser.parse(tokens)), numbers)

    return parse


def lines():
    return [ln for ln in read(INPUTS / "ambig.txt").splitlines() if ln.strip()]


def every_parse_workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function."""
    return ("ambig", lines(), EXPECTED["ambig.txt"]["values"], operator.eq, [
        ("hyperlark", lambda: every_parse("hyperlark")),
        ("lark", lambda: every_parse("lark")),
        ("parglare", parglare_every),
        ("nltk", lambda: nltk_every(nltk_parser())),
    ])


def resolve_workload():
    """The same, for the parse that the parser chooses. Each line is its own
    reference."""
    return ("ambig_resolve", lines(), lines(), is_parse_of, [
        ("hyperlark", lambda: earley("hyperlark", "ambig.lark", the_parse)),
        ("lark", lambda: earley("lark", "ambig.lark", the_parse)),
        ("parglare", parglare_first),
        ("spark-parser", spark_parse),
        ("nltk", lambda: nltk_first(nltk_parser())),
    ])
