//! santiago's rows: its Earley parser on ambig_resolve and c, on the
//! lexemes of its own lexer. A parse returns its parse trees, built in full, and
//! `as_abstract_syntax_tree` runs the grammar's actions over the first. It
//! has no ambig row: santiago 1.3.1 returns only some of the parses of a
//! longer line (32 of the 42 of one line with 5 operators, 2,862 of the
//! 4,862 of one with 9), so its values fail the check.
//!
//! On C, the lexer and the grammar are built from c.json. A santiago
//! production names either rules only or lexemes only, so each terminal has
//! a rule of its own, of the same name, whose one production is its lexeme.
use harness::{AmbigWorkload, CWorkload, Expr, Node};
use santiago::grammar::{Grammar, GrammarBuilder};
use santiago::lexer::{LexerBuilder, LexerRules};

fn lexer() -> LexerRules {
    santiago::lexer_rules!(
        "DEFAULT" | "INT" = pattern r"[0-9]+";
        "DEFAULT" | "+" = string "+";
        "DEFAULT" | "*" = string "*";
        "DEFAULT" | "WS" = pattern r"[ \t]+" => |lexer| lexer.skip();
    )
}

/// ambig.lark with actions that build each node's bracketing.
fn parses() -> Grammar<Expr> {
    fn op(op: char) -> impl Fn(Vec<Expr>) -> Expr {
        move |mut v| {
            let right = v.pop().unwrap();
            v.pop();
            Expr::op(op, v.pop().unwrap(), right)
        }
    }
    santiago::grammar!(
        "e" => rules "e" "plus" "e" => op('+');
        "e" => rules "e" "times" "e" => op('*');
        "e" => lexemes "INT" => |l| Expr::Num(l[0].raw.parse().unwrap());
        "plus" => lexemes "+" => |_| Expr::Num(0);
        "times" => lexemes "*" => |_| Expr::Num(0);
    )
}

/// c.json's terminals: the strings first, so that a keyword wins over an
/// identifier of the same length, then the patterns. Blanks are skipped.
fn c_lexer(w: &CWorkload) -> LexerRules {
    let mut b = LexerBuilder::new();
    for (name, kind, text) in &w.terminals {
        if kind == "string" {
            b.string(&["DEFAULT"], name, Box::leak(text.clone().into_boxed_str()), |l| l.take());
        }
    }
    for (name, kind, text) in &w.terminals {
        if kind == "pattern" {
            b.pattern(&["DEFAULT"], name, text, |l| l.take());
        }
    }
    b.pattern(&["DEFAULT"], "BLANK", r"\s+", |l| l.skip());
    b.finish()
}

/// c.json's rules, the start rule's first (santiago starts at the first
/// rule), with actions that build each node.
fn c_grammar(w: &CWorkload) -> Grammar<Node> {
    let mut b = GrammarBuilder::new();
    let rules = w.rules();
    for (lhs, symbols) in rules.iter().filter(|(lhs, _)| lhs == w.start()).chain(rules.iter().filter(|(lhs, _)| lhs != w.start())) {
        let lhs_name = lhs.clone();
        let symbols: Vec<&str> = symbols.iter().map(String::as_str).collect();
        b.rule_to_rules(lhs, &symbols, move |kids| Node::new(lhs_name.clone(), kids));
    }
    for (name, _, _) in &w.terminals {
        let terminal = name.clone();
        b.rule_to_lexemes(name, &[name], move |l| Node::token(terminal.clone(), l[0].raw.clone()));
    }
    b.finish()
}

fn main() {
    harness::child(|run| {
        let w = AmbigWorkload::load();
        let lexer = lexer();
        let parses = parses();
        w.resolve_row(run, "santiago", |l| {
            let lexemes = santiago::lexer::lex(&lexer, l).expect("santiago lexes the line");
            let trees = santiago::parser::parse(&parses, &lexemes).expect("santiago parses the line");
            trees[0].as_abstract_syntax_tree()
        });

        let w = CWorkload::load();
        let lexer = c_lexer(&w);
        let grammar = c_grammar(&w);
        w.resolve_row(run, "santiago", |t| {
            let lexemes = santiago::lexer::lex(&lexer, t).expect("santiago lexes the declaration");
            let trees = santiago::parser::parse(&grammar, &lexemes).expect("santiago parses the declaration");
            trees[0].as_abstract_syntax_tree()
        });
    });
}
