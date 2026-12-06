//! Hyperlark's routes through the workloads whose results are parse trees, C
//! and ATIS: Earley with the `basic` lexer. `ambiguity: Explicit` keeps every
//! parse in one tree, in which an `_ambig` node holds the alternatives at one
//! point, and `EveryParse` builds each parse from it. The default,
//! `ambiguity: Resolve`, leaves one parse, which `TheParse` reads.
use harness::Node;
use hyperlark::{Fold, FoldLeaf};
use std::iter::repeat_n;

/// The one parse that a tree with no `_ambig` node holds.
pub struct TheParse;

impl Fold for TheParse {
    type Value = Node;
    fn leaf(&mut self, name: &str, leaf: FoldLeaf<'_>) -> Node {
        Node::token(name, leaf.text())
    }
    fn rule(&mut self, name: &str, kids: Vec<Node>) -> Node {
        Node::new(name, kids)
    }
}

/// Every parse that a tree holds. A node has one for each way to take a parse
/// of each child.
pub struct EveryParse;

impl Fold for EveryParse {
    type Value = Vec<Node>;
    fn leaf(&mut self, name: &str, leaf: FoldLeaf<'_>) -> Vec<Node> {
        vec![Node::token(name, leaf.text())]
    }
    fn rule(&mut self, name: &str, kids: Vec<Vec<Node>>) -> Vec<Node> {
        if name == "_ambig" {
            return kids.into_iter().flatten().collect();
        }
        // `repeat_n` moves its last copy, so a node is copied only when it
        // goes into more than one tree.
        let mut parses = vec![Node::new(name, Vec::new())];
        for kid in kids {
            let ways = kid.len();
            let kids = repeat_n(kid, parses.len()).flatten();
            let lefts = parses.into_iter().flat_map(|left| repeat_n(left, ways));
            parses = lefts.zip(kids).map(|(mut parse, kid)| {
                parse.kids.push(kid);
                parse
            }).collect();
        }
        parses
    }
}
