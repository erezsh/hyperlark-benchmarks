#!/usr/bin/env python3
"""Fetches the ATIS grammar and test sentences, and writes them in the form
each library reads, under inputs/atis/. run.sh runs this before the legs.

ATIS is a grammar of English questions about flights, extracted from a
treebank of the DARPA ATIS3 sentences, with a randomly chosen set of test
sentences and the number of parses of each (Moore, "Improved Left-Corner
Chart Parsing for Large Context-Free Grammars", IWPT 2000). NLTK's data
packages carry it, with the lexicon written as rules. Its file says that its
license is "(probably) similar to" CC BY-NC-SA 3.0. So this harness carries
no copy: it fetches the package, checks it against a fixed digest, and writes
the package's own notices, with what it changed, to inputs/atis/NOTICE.

Every word of the lexicon is in exactly one category (a rule whose
alternatives are single words), and no other rule names a word. So the
categories are the terminals here: a word is a token of its category, and
the grammar has 357 terminals and the 4,592 other rules. The names take the
case that Lark gives them: a nonterminal's in lower case, and a category's
as W_<CATEGORY>.

The workloads take the first SENTENCES sentences that have a parse.

    python3 tools/atis.py
"""
import io
import itertools
import json
import pathlib
import re
import sys
import zipfile

import grammars

URL = "https://raw.githubusercontent.com/nltk/nltk_data/5f09e470fe339e1a119dd174ca284129a3c7a5bb/packages/grammars/large_grammars.zip"
SHA256 = "5a81e5278757fafe6e8f19b16f6e4363783635ee332c5c238a30e190f735da59"
SENTENCES = 10

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "inputs" / "atis"


def read_cfg(text):
    """NLTK's CFG notation, as large_grammars/atis.cfg uses it: the start
    symbol, and each rule's alternatives in the file's order, as lists of
    ("n", nonterminal) and ("t", word)."""
    start, rules = None, {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("%start"):
            start = line.split()[1]
            continue
        lhs, rhs = line.split("->", 1)
        for alternative in rhs.split("|"):
            symbols = [("t", s[1:-1]) if s.startswith('"') else ("n", s)
                       for s in re.findall(r'"[^"]*"|\S+', alternative)]
            rules.setdefault(lhs.strip(), []).append(symbols)
    return start, rules


def split_lexicon(start, rules):
    """(the start symbol, the rules over nonterminals, the lexicon: category
    -> words), in the names that the module's docstring gives. Exits if that
    would change the language: a word in two categories, a rule that mixes
    words with other symbols, or two symbols that get one name."""
    lexicon = {lhs for lhs, alts in rules.items() if all(len(a) == 1 and a[0][0] == "t" for a in alts)}
    name = {s: "W_" + s.upper() if s in lexicon else s.lower() for s in rules}
    if len(set(name.values())) != len(name):
        sys.exit("atis.py: two symbols differ only in case")
    words = {name[c]: [a[0][1] for a in rules[c]] for c in rules if c in lexicon}
    seen = {}
    for category, ws in words.items():
        for w in ws:
            if seen.setdefault(w, category) != category:
                sys.exit(f"atis.py: {w!r} is in two categories, {seen[w]} and {category}")
    for lhs, alts in rules.items():
        if lhs not in lexicon and any(kind == "t" or s not in rules for a in alts for kind, s in a):
            sys.exit(f"atis.py: {lhs} has a word among its symbols, or a symbol with no rule")
    return name[start], {name[lhs]: [[name[s] for _, s in a] for a in alts]
                         for lhs, alts in rules.items() if lhs not in lexicon}, words


def sentences(text):
    """(sentence, its number of parses), for each sentence that has a parse."""
    found = (re.match(r"(\d+) : (.*\S)\s*$", line) for line in text.splitlines())
    return [(m[2], int(m[1])) for m in found if m and int(m[1])]


def word_class(words):
    """A regular expression for a whole blank-separated token among `words`:
    longest first, and never a prefix of a longer token."""
    return "(?:" + "|".join(re.escape(w) for w in sorted(words, key=lambda w: (-len(w), w))) + r")(?!\S)"


def notice(*texts):
    """The file that goes with the ones written here: the comment at the top
    of each of NLTK's files, and what this script changed."""
    heads = ["\n".join(itertools.takewhile(lambda line: line.startswith("#"), t.splitlines())) for t in texts]
    return "\n\n".join([
        f"The files in this directory come from NLTK's large_grammars package:\n{URL}",
        "The notices at the top of its atis.cfg and atis_sentences.txt:",
        *heads,
        "tools/atis.py changed the notation and the names of the symbols, and moved the\n"
        "words out of the rules into a lexicon. The rules and the words are the same. Of\n"
        f"the test sentences, it took the first {SENTENCES} that have a parse.",
        "The changed files are under the same terms as the originals, and not under this\n"
        "repository's MIT license.",
    ]) + "\n"


def main():
    with zipfile.ZipFile(io.BytesIO(grammars.fetch(URL, SHA256, OUT / "large_grammars.zip"))) as z:
        cfg = z.read("large_grammars/atis.cfg").decode("latin-1")
        sent_text = z.read("large_grammars/atis_sentences.txt").decode("latin-1")
    start, rules, lexicon = split_lexicon(*read_cfg(cfg))
    category = {w: c for c, words in lexicon.items() for w in words}
    chosen = sentences(sent_text)[:SENTENCES]
    data = {"source": URL, "sha256": SHA256, "start": start, "rules": rules, "lexicon": lexicon,
            "texts": [[s, [[category[w], w] for w in s.split()]] for s, _ in chosen],
            "parses": [n for _, n in chosen]}
    terminals = [f"{c}: /{word_class(words)}/" for c, words in lexicon.items()]
    grammars.write({
        OUT / "NOTICE": notice(cfg, sent_text),
        OUT / "atis.json": json.dumps(data, indent=1) + "\n",
        OUT / "atis.lark": grammars.lark(rules, start, [*terminals, r"%ignore /\s+/"]),
        OUT / "atis.cfg": grammars.nltk(rules, start),
        OUT / "atis.bnf": grammars.bnf(rules, start),
    })


if __name__ == "__main__":
    main()
