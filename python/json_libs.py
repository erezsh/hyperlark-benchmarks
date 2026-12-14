"""The JSON workload: each library's route to the digest of json_large.json,
the sum of its numbers, each truncated to an integer."""
import math
import warnings

from common import EXPECTED, INPUTS, cython_plugins, earley, lalr, read, same, sly_runner


def json_digest_transformer(Transformer):
    """JSON to the sum of its numbers, each truncated to an integer."""

    class T(Transformer):
        def number(self, c):
            return float(math.trunc(float(c[0])))

        def string(self, c):
            return 0.0

        def true(self, c):
            return 0.0

        def false(self, c):
            return 0.0

        def null(self, c):
            return 0.0

        def array(self, c):
            return sum(c)

        def object(self, c):
            return sum(c)

        def pair(self, c):
            return c[1]

    return T


def json_digest_transformer_cython(Transformer):
    """The same, for lark-cython, whose tokens are not str."""

    class T(json_digest_transformer(Transformer)):
        def number(self, c):
            return float(math.trunc(float(c[0].value)))

    return T


def sly_json():
    from sly import Lexer, Parser

    # sly's metaclass resolves the bare token names and `_` in these bodies.
    class JsonLexer(Lexer):
        tokens = {STRING, NUMBER, TRUE, FALSE, NULL}  # noqa: F821
        literals = {"{", "}", "[", "]", ":", ","}
        ignore = " \t\n\r"
        STRING = r'"(?:[^"\\]|\\.)*"'
        NUMBER = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
        TRUE = r"true"
        FALSE = r"false"
        NULL = r"null"

    class JsonParser(Parser):
        tokens = JsonLexer.tokens

        @_("object", "array", "num_v", "other_v")  # noqa: F821
        def value(self, p):
            return p[0]

        @_("NUMBER")  # noqa: F821
        def num_v(self, p):
            return float(math.trunc(float(p.NUMBER)))

        @_("STRING", "TRUE", "FALSE", "NULL")  # noqa: F821
        def other_v(self, p):
            return 0.0

        @_('"{" "}"')  # noqa: F821
        def object(self, p):
            return 0.0

        @_('"{" members "}"')  # noqa: F821
        def object(self, p):  # noqa: F811
            return p.members

        @_("pair")  # noqa: F821
        def members(self, p):
            return p.pair

        @_('members "," pair')  # noqa: F821
        def members(self, p):  # noqa: F811
            return p.members + p.pair

        @_('STRING ":" value')  # noqa: F821
        def pair(self, p):
            return p.value

        @_('"[" "]"')  # noqa: F821
        def array(self, p):
            return 0.0

        @_('"[" elements "]"')  # noqa: F821
        def array(self, p):  # noqa: F811
            return p.elements

        @_("value")  # noqa: F821
        def elements(self, p):
            return p.value

        @_('elements "," value')  # noqa: F821
        def elements(self, p):  # noqa: F811
            return p.elements + p.value

    return sly_runner(JsonLexer, JsonParser)


def parsimonious_json():
    from parsimonious.grammar import Grammar

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        g = Grammar(r'''
value    = ws (object / array / string / number / true / false / null) ws
object   = "{" (members / ws) "}"
members  = pair (comma pair)*
pair     = ws string ws ":" value
array    = "[" (items / ws) "]"
items    = value (comma value)*
comma    = ws ","
string   = ~"\"(?:[^\"\\\\]|\\\\.)*\""
number   = ~"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
true     = "true"
false    = "false"
null     = "null"
ws       = ~"[ \t\n\r]*"
''')

    # A plain walk, as for calc: the digest is the sum of the numbers.
    def digest(node):
        if node.expr_name == "number":
            return float(math.trunc(float(node.text)))
        return sum(digest(c) for c in node.children)

    return lambda text: digest(g.parse(text))


def workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function."""
    return ("json", [read(INPUTS / "json_large.json")], [EXPECTED["json_large.json"]["digest"]], same, [
        ("hyperlark", lambda: lalr("hyperlark", "json.lark", json_digest_transformer)),
        ("hyperlark-earley", lambda: earley("hyperlark", "json.lark", json_digest_transformer)),
        ("lark", lambda: lalr("lark", "json.lark", json_digest_transformer)),
        ("lark-cython", lambda: lalr("lark", "json.lark", json_digest_transformer_cython, **cython_plugins())),
        ("lark-earley", lambda: earley("lark", "json.lark", json_digest_transformer)),
        ("sly", sly_json),
        ("parsimonious", parsimonious_json),
    ])
