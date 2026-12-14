//! Hyperlark's route through the C workload: Earley with the `basic` lexer,
//! on c.lark. The default, `ambiguity: Resolve`, leaves one parse, which
//! `Tree` reads.
use harness::Node;
use hyperlark::{Fold, FoldLeaf};

/// The one parse that a tree with no `_ambig` node holds, with c.json's
/// symbols.
pub struct Tree;

impl Fold for Tree {
    type Value = Node;
    fn leaf(&mut self, name: &str, leaf: FoldLeaf<'_>) -> Node {
        Node::token(name, leaf.text())
    }
    fn rule(&mut self, name: &str, kids: Vec<Node>) -> Node {
        Node::new(name, kids)
    }
}
