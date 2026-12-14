"""The calc workload: each library's route to the value of every line of
calc_large.txt, one parse per line."""
import warnings

from common import EXPECTED, INPUTS, cython_plugins, earley, fdiv, lalr, read, same, sly_runner


def calc_transformer(Transformer):
    """calc to its value: every variable is 1.0, `NAME = sum` gives the sum."""

    class T(Transformer):
        def start(self, c):
            return c[0]

        def number(self, c):
            return float(c[0])

        def add(self, c):
            return c[0] + c[1]

        def sub(self, c):
            return c[0] - c[1]

        def mul(self, c):
            return c[0] * c[1]

        def div(self, c):
            return fdiv(c[0], c[1])

        def neg(self, c):
            return -c[0]

        def var(self, c):
            return 1.0

        def assign_var(self, c):
            return c[-1]

    return T


def calc_transformer_cython(Transformer):
    """The same, for lark-cython, whose tokens are not str."""

    class T(calc_transformer(Transformer)):
        def number(self, c):
            return float(c[0].value)

    return T


def sly_calc():
    from sly import Lexer, Parser

    # sly's metaclass resolves the bare token names and `_` in these bodies.
    class CalcLexer(Lexer):
        tokens = {NUMBER, NAME}  # noqa: F821
        literals = {"+", "-", "*", "/", "(", ")", "="}
        ignore = " \t"
        NUMBER = r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
        NAME = r"[a-zA-Z_]\w*"

    class CalcParser(Parser):
        tokens = CalcLexer.tokens
        precedence = (("left", "+", "-"), ("left", "*", "/"), ("right", "UMINUS"))

        @_("expr")  # noqa: F821
        def start(self, p):
            return p.expr

        @_('NAME "=" expr')  # noqa: F821
        def start(self, p):  # noqa: F811
            return p.expr

        @_('expr "+" expr', 'expr "-" expr', 'expr "*" expr', 'expr "/" expr')  # noqa: F821
        def expr(self, p):
            a, op, b = p[0], p[1], p[2]
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            return fdiv(a, b)

        @_('"(" expr ")"')  # noqa: F821
        def expr(self, p):  # noqa: F811
            return p.expr

        @_('"-" expr %prec UMINUS')  # noqa: F821
        def expr(self, p):  # noqa: F811
            return -p.expr

        @_("NUMBER")  # noqa: F821
        def expr(self, p):  # noqa: F811
            return float(p.NUMBER)

        @_("NAME")  # noqa: F821
        def expr(self, p):  # noqa: F811
            return 1.0

    return sly_runner(CalcLexer, CalcParser)


def parsimonious_calc():
    from parsimonious.grammar import Grammar

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        g = Grammar(r'''
start   = ws (assign / sum) ws
assign  = name ws "=" sum
sum     = product (ws add_op product)*
product = atom (ws mul_op atom)*
atom    = ws (paren / neg / number / name)
paren   = "(" sum ws ")"
neg     = "-" atom
add_op  = "+" / "-"
mul_op  = "*" / "/"
number  = ~"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
name    = ~"[a-zA-Z_][a-zA-Z0-9_]*"
ws      = ~"[ \t]*"
''')

    def ev(node):
        n = node.expr_name
        if n == "number":
            return float(node.text)
        if n == "name":
            return 1.0
        if n in ("start", "paren", "atom"):
            return ev(node.children[1])
        if n == "assign":
            return ev(node.children[3])
        if n == "neg":
            return -ev(node.children[1])
        if n in ("sum", "product"):
            val = ev(node.children[0])
            for rep in node.children[1].children:
                op = rep.children[1].text
                rhs = ev(rep.children[2])
                if op == "+":
                    val = val + rhs
                elif op == "-":
                    val = val - rhs
                elif op == "*":
                    val = val * rhs
                else:
                    val = fdiv(val, rhs)
            return val
        for ch in node.children:  # an ordered choice: the alternative that matched
            r = ev(ch)
            if r is not None:
                return r
        return None

    return lambda text: ev(g.parse(text))


def workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function."""
    lines = [ln for ln in read(INPUTS / "calc_large.txt").splitlines() if ln.strip()]
    return ("calc", lines, EXPECTED["calc_large.txt"]["answers"], same, [
        ("hyperlark", lambda: lalr("hyperlark", "calc.lark", calc_transformer)),
        ("hyperlark-earley", lambda: earley("hyperlark", "calc.lark", calc_transformer)),
        ("lark", lambda: lalr("lark", "calc.lark", calc_transformer)),
        ("lark-cython", lambda: lalr("lark", "calc.lark", calc_transformer_cython, **cython_plugins())),
        ("lark-earley", lambda: earley("lark", "calc.lark", calc_transformer)),
        ("sly", sly_calc),
        ("parsimonious", parsimonious_calc),
    ])
