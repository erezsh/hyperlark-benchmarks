//! Hyperlark's routes through the ambiguous workloads: Earley with the
//! `basic` lexer, which parses a fixed token stream, as the other Rust
//! libraries here do. `ambiguity: Explicit` keeps every parse under `_ambig`
//! nodes, and `EveryValue` turns each such node into the values of its
//! parses. The default, `ambiguity: Resolve`, leaves one parse, which
//! `TheParse` reads.
use hyperlark::{Fold, FoldLeaf};
use harness::{cross, Expr};

/// The values of every parse that a tree holds.
pub struct EveryValue;

impl Fold for EveryValue {
    type Value = Vec<i64>;
    fn leaf(&mut self, _name: &str, leaf: FoldLeaf<'_>) -> Vec<i64> {
        vec![leaf.text().parse().unwrap()]
    }
    fn rule(&mut self, name: &str, mut kids: Vec<Vec<i64>>) -> Vec<i64> {
        match name {
            "add" => cross(&kids[0], &kids[1], '+'),
            "mul" => cross(&kids[0], &kids[1], '*'),
            "_ambig" => kids.concat(),
            // start and number: their one child.
            _ => kids.swap_remove(0),
        }
    }
}

/// The one parse that a tree with no `_ambig` node holds.
pub struct TheParse;

impl Fold for TheParse {
    type Value = Expr;
    fn leaf(&mut self, _name: &str, leaf: FoldLeaf<'_>) -> Expr {
        Expr::Num(leaf.text().parse().unwrap())
    }
    fn rule(&mut self, name: &str, mut kids: Vec<Expr>) -> Expr {
        match name {
            "add" | "mul" => {
                let right = kids.pop().unwrap();
                let left = kids.pop().unwrap();
                Expr::op(if name == "add" { '+' } else { '*' }, left, right)
            }
            "start" | "number" => kids.swap_remove(0),
            other => panic!("unexpected node {other} in a resolved parse"),
        }
    }
}
