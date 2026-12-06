//! bnf's rows: its Earley parser on the ambiguous workloads. bnf reads a BNF
//! grammar at run time and has no lexer, so the grammar spells out the
//! digits and the blanks that ambig.lark leaves to its lexer. Its parser
//! returns an iterator over every parse tree. `ambig` evaluates each tree;
//! `ambig_resolve` takes the first one. On C and ATIS, the grammars are c.bnf
//! and atis.bnf, whose terminals are the terminals' names with a blank after
//! each, so a text is read as its tokens' terminals, which the harness finds
//! in the timed loop. `c` and `atis_resolve` take the first tree, and `atis`
//! builds them all.
use bnf::{Grammar, GrammarParser, ParseTree, ParseTreeNode, Term};
use harness::{AmbigWorkload, AtisWorkload, CWorkload, Expr, Node, TreeWorkload};

/// The language of ambig.lark. The blanks go after each token (and at the
/// start), so a blank run belongs to one `<ws>` only and adds no parses.
/// This form is about twice as fast in bnf as blanks around each operator.
const GRAMMAR: &str = r#"
<start> ::= <ws> <e>
<e> ::= <e> "+" <ws> <e> | <e> "*" <ws> <e> | <int> <ws>
<int> ::= <digit> | <digit> <int>
<digit> ::= "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9"
<ws> ::= "" | " " <ws> | "	" <ws>
"#;

fn name<'a>(t: &'a ParseTree) -> &'a str {
    match t.lhs {
        Term::Nonterminal(n) => n,
        Term::Terminal(t) => t,
    }
}

/// The rule children of a node, in order: the `<e>` and `<int>` operands,
/// with the blanks left out.
fn operands<'a, 'g>(t: &'a ParseTree<'g>) -> impl Iterator<Item = &'a ParseTree<'g>> {
    t.rhs_iter().filter_map(|n| match n {
        ParseTreeNode::Nonterminal(c) if name(c) != "ws" => Some(c),
        _ => None,
    })
}

/// The operator of an `<e>` node: its one terminal child, if any.
fn operator(t: &ParseTree) -> Option<char> {
    t.rhs_iter().find_map(|n| match n {
        ParseTreeNode::Terminal(s) => s.chars().next(),
        _ => None,
    })
}

/// The digits of an `<int>` node, as a number.
fn int(t: &ParseTree, acc: i64) -> i64 {
    let mut acc = acc;
    for n in t.rhs_iter() {
        if let ParseTreeNode::Nonterminal(c) = n {
            acc = match name(c) {
                "digit" => match c.rhs_iter().next() {
                    Some(ParseTreeNode::Terminal(d)) => acc * 10 + i64::from(d.as_bytes()[0] - b'0'),
                    _ => unreachable!("a digit is one terminal"),
                },
                _ => int(c, acc),
            };
        }
    }
    acc
}

fn value(t: &ParseTree) -> i64 {
    match name(t) {
        "int" => int(t, 0),
        _ => {
            let mut kids = operands(t);
            let left = value(kids.next().expect("an operand"));
            match (operator(t), kids.next()) {
                (Some('+'), Some(right)) => left + value(right),
                (Some('*'), Some(right)) => left * value(right),
                _ => left,
            }
        }
    }
}

fn parse_of(t: &ParseTree) -> Expr {
    match name(t) {
        "int" => Expr::Num(int(t, 0)),
        _ => {
            let mut kids = operands(t);
            let left = parse_of(kids.next().expect("an operand"));
            match (operator(t), kids.next()) {
                (Some(op), Some(right)) => Expr::op(op, left, parse_of(right)),
                _ => left,
            }
        }
    }
}

/// A tree as `Node`s: a terminal's node takes the next token's text.
fn node<'t>(t: &ParseTree, texts: &mut impl Iterator<Item = &'t str>) -> Node {
    let kids = t.rhs_iter().map(|n| match n {
        ParseTreeNode::Nonterminal(c) => node(c, texts),
        ParseTreeNode::Terminal(s) => Node::token(s.trim_end(), texts.next().expect("a token")),
    });
    Node::new(name(t), kids.collect())
}

/// What `take` makes of the trees of the text whose tokens are `tokens`. The
/// text is read as its tokens' terminals, each with a blank after it.
fn trees<T>(parser: &GrammarParser, tokens: &[(&str, &str)], take: impl FnOnce(&mut dyn Iterator<Item = Node>) -> T) -> T {
    let input: String = tokens.iter().map(|(kind, _)| format!("{kind} ")).collect();
    let mut nodes = parser.parse_input(&input).map(|t| node(&t, &mut tokens.iter().map(|(_, text)| *text)));
    take(&mut nodes)
}

fn first(nodes: &mut dyn Iterator<Item = Node>) -> Node {
    nodes.next().expect("a parse")
}

fn grammar(w: &TreeWorkload) -> Grammar {
    w.bnf.parse().expect("bnf reads the grammar")
}

fn main() {
    harness::child(|run| {
        let grammar: Grammar = GRAMMAR.parse().expect("bnf reads the grammar");
        let parser = grammar.build_parser().expect("bnf builds the parser");
        let w = AmbigWorkload::load();
        w.every_parse_row(run, "bnf", |l| parser.parse_input(l).map(|t| value(&t)).collect());
        w.resolve_row(run, "bnf", |l| parse_of(&parser.parse_input(l).next().expect("a parse")));

        let w = CWorkload::load();
        let grammar = self::grammar(&w.trees);
        let parser = grammar.build_parser().expect("bnf builds the C parser");
        let scanner = w.scanner();
        w.resolve_row(run, "bnf", |t| trees(&parser, &scanner.tokens(t), first));

        let w = AtisWorkload::load();
        let grammar = self::grammar(&w.trees);
        let parser = grammar.build_parser().expect("bnf builds the ATIS parser");
        w.every_parse_row(run, "bnf", |s| trees(&parser, &w.tokens(s), |nodes| nodes.collect()));
        w.resolve_row(run, "bnf", |s| trees(&parser, &w.tokens(s), first));
    });
}
