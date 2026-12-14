#!/usr/bin/env python3
"""Fetches a C grammar, and writes it, with the C input split into top-level
declarations, in the form each library reads, under inputs/c/. run.sh runs
this before the legs.

The grammar is Jutta Degener's yacc grammar for C11, which goes back to Jeff
Lee's of 1985. It comes with no license, so this harness fetches it, and
checks the page against a fixed digest, instead of carrying a copy.

C is parsed here without a symbol table, so a typedef name is an
identifier, and the grammar is ambiguous wherever only the symbol table
could tell a type from a variable: `a * b;` declares b or multiplies,
`f(x);` declares x or calls f, `(a) - b` casts or subtracts. Three changes
to the grammar make it read typedef names as identifiers:
  - TYPEDEF_NAME becomes IDENTIFIER;
  - ENUMERATION_CONSTANT goes, since an enumeration constant is an
    identifier in an expression already;
  - the type specifiers keep C11's constraint (6.7.2p2) that a typedef name
    is the only type specifier in its list, and that a list has at least
    one. Without it, `T x;` would also read as two type names that declare
    nothing.

The input is tree-sitter's lib/src/lexer.c, preprocessed, in
inputs/tree_sitter_lexer.i. Each top-level declaration is parsed on its own.

    python3 tools/c.py
"""
import hashlib
import html
import json
import os
import pathlib
import re
import sys
import tempfile
import urllib.request

URL = "https://www.quut.com/c/ANSI-C-grammar-y-2011.html"
SHA256 = "279749f4f81b404c0f4e28c5dedd7e15e8a084c00bc7bb9c23397b688fb4d1c7"

ROOT = pathlib.Path(__file__).resolve().parent.parent
INPUT = ROOT / "inputs" / "tree_sitter_lexer.i"
OUT = ROOT / "inputs" / "c"
PAGE = OUT / "ANSI-C-grammar-y-2011.html"
# rustemo generates its parser when the Rust leg is built, from a grammar
# file under the crate's directory.
RUSTEMO = ROOT / "rust" / "src" / "bin" / "rustemo" / "c_parse.rustemo"
START = "translation_unit"

# The terminals, by the grammar's names: each keyword and operator's text.
KEYWORDS = {
    "TYPEDEF": "typedef", "EXTERN": "extern", "STATIC": "static", "AUTO": "auto", "REGISTER": "register",
    "INLINE": "inline", "CONST": "const", "RESTRICT": "restrict", "VOLATILE": "volatile", "BOOL": "_Bool",
    "CHAR": "char", "SHORT": "short", "INT": "int", "LONG": "long", "SIGNED": "signed",
    "UNSIGNED": "unsigned", "FLOAT": "float", "DOUBLE": "double", "VOID": "void", "COMPLEX": "_Complex",
    "IMAGINARY": "_Imaginary", "STRUCT": "struct", "UNION": "union", "ENUM": "enum", "CASE": "case",
    "DEFAULT": "default", "IF": "if", "ELSE": "else", "SWITCH": "switch", "WHILE": "while", "DO": "do",
    "FOR": "for", "GOTO": "goto", "CONTINUE": "continue", "BREAK": "break", "RETURN": "return",
    "ALIGNAS": "_Alignas", "ALIGNOF": "_Alignof", "ATOMIC": "_Atomic", "GENERIC": "_Generic",
    "NORETURN": "_Noreturn", "STATIC_ASSERT": "_Static_assert", "THREAD_LOCAL": "_Thread_local",
    "FUNC_NAME": "__func__", "SIZEOF": "sizeof",
}
OPERATORS = {
    "ELLIPSIS": "...", "RIGHT_ASSIGN": ">>=", "LEFT_ASSIGN": "<<=", "ADD_ASSIGN": "+=", "SUB_ASSIGN": "-=",
    "MUL_ASSIGN": "*=", "DIV_ASSIGN": "/=", "MOD_ASSIGN": "%=", "AND_ASSIGN": "&=", "XOR_ASSIGN": "^=",
    "OR_ASSIGN": "|=", "RIGHT_OP": ">>", "LEFT_OP": "<<", "INC_OP": "++", "DEC_OP": "--", "PTR_OP": "->",
    "AND_OP": "&&", "OR_OP": "||", "LE_OP": "<=", "GE_OP": ">=", "EQ_OP": "==", "NE_OP": "!=",
}
# The grammar writes these as character literals; here they are named too.
CHARACTERS = {
    ";": "SEMI", "{": "LBRACE", "}": "RBRACE", ",": "COMMA", ":": "COLON", "=": "ASSIGN", "(": "LPAREN",
    ")": "RPAREN", "[": "LBRACKET", "]": "RBRACKET", ".": "DOT", "&": "AMP", "!": "BANG", "~": "TILDE",
    "-": "MINUS", "+": "PLUS", "*": "STAR", "/": "SLASH", "%": "PERCENT", "<": "LT", ">": "GT",
    "^": "CARET", "|": "PIPE", "?": "QUESTION",
}
# The terminals with a pattern, as regular expressions that Python, Rust's
# regex crate and JavaScript read alike. A string literal takes the ones
# that follow it, as translation phase 6 joins them.
STRING = r'(?:u8|u|U|L)?"(?:[^"\\\n]|\\.)*"'
PATTERNS = {
    "IDENTIFIER": r"[A-Za-z_][A-Za-z_0-9]*",
    "F_CONSTANT": r"(?:[0-9]+[eE][+-]?[0-9]+|[0-9]*\.[0-9]+(?:[eE][+-]?[0-9]+)?|[0-9]+\.(?:[eE][+-]?[0-9]+)?)[fFlL]?",
    "I_CONSTANT": r"(?:(?:0[xX][0-9a-fA-F]+|[1-9][0-9]*|0[0-7]*)(?:[uU](?:ll|LL|l|L)?|(?:ll|LL|l|L)[uU]?)?"
                  r"|(?:u|U|L)?'(?:[^'\\\n]|\\.)+')",
    "STRING_LITERAL": rf"{STRING}(?:\s*{STRING})*",
}
BLANK = r"\s+"


def fetch():
    """The page's bytes: the copy in inputs/c/ when it has the digest, else a
    new download, which must have it."""
    if PAGE.exists():
        data = PAGE.read_bytes()
        if hashlib.sha256(data).hexdigest() == SHA256:
            return data
    with urllib.request.urlopen(URL, timeout=60) as response:
        data = response.read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256:
        sys.exit(f"c.py: {URL} has sha256 {got}, not {SHA256}")
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=OUT, delete=False) as f:
        f.write(data)
    os.replace(f.name, PAGE)
    return data


def read_yacc(page):
    """The rules of the page's yacc grammar, in its order: name -> its
    alternatives, each a list of symbols, with a character literal as its
    name in CHARACTERS."""
    text = html.unescape(re.sub(r"<[^>]+>", "", page.decode("latin-1")))
    rules_text = text.split("%%")[1]
    rules_text = re.sub(r"/\*.*?\*/", "", rules_text, flags=re.S)
    rules = {}
    for m in re.finditer(r"(\w+)\s*:(.*?)\n\s*;", rules_text, flags=re.S):
        alternatives = []
        for alternative in m[2].split("\n\t|"):
            symbols = re.findall(r"'[^']+'|\w+", alternative)
            alternatives.append([CHARACTERS[s[1:-1]] if s.startswith("'") else s for s in symbols])
        rules[m[1]] = alternatives
    return rules


def without_typedefs(rules):
    """The grammar with typedef names read as identifiers (see the module's
    docstring)."""
    rules = {lhs: [["IDENTIFIER" if s == "TYPEDEF_NAME" else s for s in a]
                   for a in alts if "ENUMERATION_CONSTANT" not in a]
             for lhs, alts in rules.items()}
    assert ["IDENTIFIER"] in rules["type_specifier"]
    rules["type_specifier"].remove(["IDENTIFIER"])

    def one_type(name, others, builtins):
        """A list with either type specifiers that aren't typedef names, or
        one identifier, among `others`."""
        rules[name] = [[others, builtins], [builtins],
                       [others, "IDENTIFIER", others], [others, "IDENTIFIER"], ["IDENTIFIER", others], ["IDENTIFIER"]]

    rules["non_type_specifiers"] = [["non_type_specifier"], ["non_type_specifiers", "non_type_specifier"]]
    rules["non_type_specifier"] = [["storage_class_specifier"], ["type_qualifier"], ["function_specifier"],
                                   ["alignment_specifier"]]
    rules["builtin_declaration_specifiers"] = [["type_specifier"], ["builtin_declaration_specifiers", "type_specifier"],
                                               ["builtin_declaration_specifiers", "non_type_specifier"]]
    one_type("declaration_specifiers", "non_type_specifiers", "builtin_declaration_specifiers")
    rules["builtin_specifier_qualifiers"] = [["type_specifier"], ["builtin_specifier_qualifiers", "type_specifier"],
                                             ["builtin_specifier_qualifiers", "type_qualifier"]]
    one_type("specifier_qualifier_list", "type_qualifier_list", "builtin_specifier_qualifiers")
    return rules


def terminals(rules):
    """name -> ("string", text) or ("pattern", regex), for each terminal the
    rules name."""
    strings = {**KEYWORDS, **OPERATORS, **{n: c for c, n in CHARACTERS.items()}}
    used = {s for alts in rules.values() for a in alts for s in a if s not in rules}
    unknown = used - strings.keys() - PATTERNS.keys()
    if unknown:
        sys.exit(f"c.py: no text for the terminals {sorted(unknown)}")
    return {n: ("string", strings[n]) if n in strings else ("pattern", PATTERNS[n]) for n in sorted(used)}


def tokenizer(terms):
    """A regular expression whose groups name each token's terminal: the
    patterns, and the strings longest first; a keyword is read as an
    identifier and looked up, so it never takes the start of a longer one."""
    words = {text: n for n, (kind, text) in terms.items() if kind == "string" and re.fullmatch(r"\w+", text)}
    others = sorted(((n, text) for n, (kind, text) in terms.items() if kind == "string" and text not in words),
                    key=lambda nt: -len(nt[1]))
    parts = [f"(?P<BLANK>{BLANK})"]
    parts += [f"(?P<{n}>{PATTERNS[n]})" for n in ("STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER")]
    parts += [f"(?P<{n}>{re.escape(text)})" for n, text in others]
    return re.compile("|".join(parts)), words


def tokens(text, scanner):
    """[terminal, text] for each token of `text`."""
    regex, words = scanner
    out, at = [], 0
    while at < len(text):
        m = regex.match(text, at)
        if not m:
            sys.exit(f"c.py: no token at {text[at:at + 30]!r}")
        at = m.end()
        if m.lastgroup == "BLANK":
            continue
        out.append([words.get(m[0], m.lastgroup) if m.lastgroup == "IDENTIFIER" else m.lastgroup, m[0]])
    return out


def declarations(text, scanner):
    """The text of each top-level declaration: a function definition ends at
    the '}' that closes its body, anything else at a ';' outside braces."""
    regex, _ = scanner
    out, start, depth, previous, body = [], 0, 0, None, False
    for m in regex.finditer(text):
        kind = m.lastgroup
        if kind == "BLANK":
            continue
        if kind == "LBRACE":
            body = body or (depth == 0 and previous == "RPAREN")
            depth += 1
        elif kind == "RBRACE":
            depth -= 1
            if depth == 0 and body:
                out.append(text[start:m.end()].strip())
                start, body = m.end(), False
        elif kind == "SEMI" and depth == 0:
            out.append(text[start:m.end()].strip())
            start = m.end()
        previous = kind
    if text[start:].strip():
        sys.exit("c.py: the input ends inside a declaration")
    return out


def lark(rules, start, terms):
    """For Hyperlark and Lark: every terminal named, so each one stays in
    the tree, and blanks ignored. `?start` passes on the start rule's tree,
    so the root is the start symbol's node."""
    def pattern(kind, text):
        return json.dumps(text) if kind == "string" else f"/{text}/"
    lines = [f"?start: {start}"]
    lines += [f"{lhs}: " + "\n    | ".join(" ".join(a) for a in alts) for lhs, alts in rules.items()]
    # A float can start as an integer does (`1.5`). The other scanners try
    # F_CONSTANT before I_CONSTANT. Lark's lexer orders patterns of the same
    # priority by the longest match each can make, then by the length of the
    # regex: both match without limit, and I_CONSTANT's regex is longer, so
    # it would go first.
    priority = {"F_CONSTANT": ".2"}
    lines += [f"{n}{priority.get(n, '')}: {pattern(*terms[n])}" for n in terms]
    lines += [f"%ignore /{BLANK}/"]
    return "\n".join(lines) + "\n"


def nltk(rules, start):
    """For NLTK, whose terminals are tokens: each terminal's name, quoted.
    The start rule comes first."""
    sym = lambda s: s if s in rules else f"'{s}'"
    order = sorted(rules, key=lambda lhs: lhs != start)
    return "\n".join(f"{lhs} -> " + " | ".join(" ".join(map(sym, a)) for a in rules[lhs]) for lhs in order) + "\n"


def bnf(rules, start):
    """For bnf, which reads characters: each terminal's name with a blank
    after it. A declaration is read as its terminals' names, each with a
    blank after it."""
    sym = lambda s: f"<{s}>" if s in rules else f'"{s} "'
    order = sorted(rules, key=lambda lhs: lhs != start)
    return "\n".join(f"<{lhs}> ::= " + " | ".join(" ".join(map(sym, a)) for a in rules[lhs]) for lhs in order) + "\n"


def parglare(rules, start, terms):
    """For parglare: the start rule first, and each terminal with no
    pattern, so the harness's recognizers read it from a list of tokens.
    parglare's own lexer tries only the tokens that the parser expects at a
    point, so after `(length)` read as a cast it would take `&&` as two `&`;
    C's lexer takes the longest token wherever it is."""
    order = sorted(rules, key=lambda lhs: lhs != start)
    lines = [f"{lhs}: " + "\n    | ".join(" ".join(a) for a in rules[lhs]) + ";" for lhs in order]
    lines += ["", "terminals"] + [f"{n}: ;" for n in terms]
    return "\n".join(lines) + "\n"


def rustemo(rules, start, terms):
    """For rustemo: the start rule first. rustemo's names for rules and
    terminals are in CamelCase, and a rule's name must differ from every
    terminal's."""
    camel = lambda s: "".join(w.capitalize() for w in s.split("_"))
    term = lambda n: "T" + camel(n)
    sym = lambda s: camel(s) if s in rules else term(s)

    def pattern(kind, text):
        if kind == "string":
            return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"
        return "/" + text.replace("/", "\\/") + "/"
    order = sorted(rules, key=lambda lhs: lhs != start)
    lines = [f"{camel(lhs)}: " + "\n    | ".join(" ".join(map(sym, a)) for a in rules[lhs]) + ";" for lhs in order]
    lines += ["", "terminals"] + [f"{term(n)}: {pattern(*terms[n])};" for n in terms]
    lines += [r"KEYWORD: /\w+/;"]
    return "\n".join(lines) + "\n"


def main():
    rules = without_typedefs(read_yacc(fetch()))
    terms = terminals(rules)
    scanner = tokenizer(terms)
    text = INPUT.read_text(encoding="utf-8")
    decls = []
    for d in declarations(text, scanner):
        toks = tokens(d, scanner)
        decls.append([d, toks])
    data = {"source": URL, "sha256": SHA256, "input": INPUT.name, "start": START, "rules": rules,
            "terminals": {n: list(v) for n, v in terms.items()}, "blank": BLANK,
            "declarations": decls}
    files = {
        OUT / "c.json": json.dumps(data, indent=1) + "\n",
        OUT / "c.lark": lark(rules, START, terms),
        OUT / "c.cfg": nltk(rules, START),
        OUT / "c.bnf": bnf(rules, START),
        OUT / "c.pg": parglare(rules, START, terms),
        RUSTEMO: rustemo(rules, START, terms),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for path, content in files.items():
        # Written only when it changes, so a build that reads it isn't redone.
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
