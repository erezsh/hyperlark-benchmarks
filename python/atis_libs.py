"""The ATIS workloads, on the grammar and sentences that tools/atis.py writes
to inputs/atis/. `atis` returns every parse of each sentence, each a tree of
its own: as many as the number published with the sentence, all different, and
all parses of the sentence under the grammar. `atis_resolve` returns the one
parse that the library chooses. tree_libs builds the trees.

The grammar's terminals are the word categories. Hyperlark's and Lark's lexers
find a word's category, and the harness looks it up for the others, inside the
timed loop. spark-parser returns one parse, so it has no `atis` row."""
import tree_libs

NAME = "atis"


def scanner(d):
    category = {w: c for c, words in d["lexicon"].items() for w in words}
    return lambda text: [(category[w], w) for w in text.split()]


def every_checker(d):
    """Whether `trees` are all the parses of a sentence, which has `n`."""
    is_parse = tree_libs.checker(d)

    def all_parses(trees, expected):
        text, n = expected
        return len(trees) == n == len(set(map(repr, trees))) and all(is_parse(t, text) for t in trees)

    return all_parses


def every_parse_workload():
    """(name, targets, expected results, how a result is compared with its
    expected one, [(library, build)]): build returns the parse function."""
    d = tree_libs.data(NAME)
    sentences = [text for text, _ in d["texts"]]
    return ("atis", sentences, list(zip(sentences, d["parses"])), every_checker(d), [
        ("hyperlark", lambda: tree_libs.lark_every("hyperlark", NAME)),
        ("lark", lambda: tree_libs.lark_every("lark", NAME)),
        ("nltk", lambda: tree_libs.nltk_every(NAME, scanner(d))),
    ])


def resolve_workload():
    """The same, for the parse that the library chooses. Each sentence is its
    own reference."""
    d = tree_libs.data(NAME)
    sentences = [text for text, _ in d["texts"]]
    return ("atis_resolve", sentences, sentences, tree_libs.checker(d), [
        ("hyperlark", lambda: tree_libs.lark_chosen("hyperlark", NAME)),
        ("lark", lambda: tree_libs.lark_chosen("lark", NAME)),
        ("spark-parser", lambda: tree_libs.spark_chosen(d, scanner(d))),
        ("nltk", lambda: tree_libs.nltk_chosen(NAME, scanner(d))),
    ])
