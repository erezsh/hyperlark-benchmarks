"""What c.py and atis.py share: fetching a file that this harness carries no
copy of, and writing a grammar in the form each library reads.

A grammar here is its start symbol and its rules, name -> its alternatives,
each a list of symbols; a symbol with no rule is a terminal. Rule names are in
lower case and terminals in upper case, as Lark has them."""
import hashlib
import os
import sys
import tempfile
import urllib.request


def fetch(url, sha256, path):
    """The bytes of `url`: the copy at `path` when it has the digest, else a
    new download, which must have it."""
    if path.exists():
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() == sha256:
            return data
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    got = hashlib.sha256(data).hexdigest()
    if got != sha256:
        sys.exit(f"{url} has sha256 {got}, not {sha256}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)
    return data


def write(files):
    """Writes each path's text, only when it changes, so a build that reads
    it isn't redone."""
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")


def start_first(rules, start):
    return sorted(rules, key=lambda lhs: lhs != start)


def lark(rules, start, terminals):
    """For Hyperlark and Lark: the rules, then `terminals`, the lines that
    define them. Every terminal has a name, so each one stays in the tree.
    `?start` passes on the start rule's tree, so the root is the start
    symbol's node."""
    lines = [f"?start: {start}"]
    lines += [f"{lhs}: " + "\n    | ".join(" ".join(a) for a in alts) for lhs, alts in rules.items()]
    return "\n".join([*lines, *terminals]) + "\n"


def nltk(rules, start):
    """For NLTK, whose terminals are tokens: each terminal's name, quoted.
    The start rule comes first."""
    sym = lambda s: s if s in rules else f"'{s}'"
    return "\n".join(f"{lhs} -> " + " | ".join(" ".join(map(sym, a)) for a in rules[lhs])
                     for lhs in start_first(rules, start)) + "\n"


def bnf(rules, start):
    """For bnf, which reads characters: each terminal's name with a blank
    after it. A text is read as its tokens' terminals' names, each with a
    blank after it."""
    sym = lambda s: f"<{s}>" if s in rules else f'"{s} "'
    return "\n".join(f"<{lhs}> ::= " + " | ".join(" ".join(map(sym, a)) for a in rules[lhs])
                     for lhs in start_first(rules, start)) + "\n"
