//! Hyperlark's rows. `hyperlark` computes the value during the parse and
//! builds no tree; `hyperlark-tree` builds the tree, then folds it. On the
//! ambiguous workloads, `hyperlark` is Earley (ambig.rs), and on C and ATIS
//! too (tree.rs). A source build (feature `source`) adds rows that call
//! hyperlark-core directly.
use hyperlark::{Ambiguity, Lark, LarkOptions, LexerSpec, ParserKind};
use harness::{AmbigWorkload, AtisWorkload, CWorkload, CalcWorkload, JsonWorkload};

mod ambig;
mod calc;
mod json;
mod tree;

fn hyperlark(grammar: &str, parser: ParserKind) -> Lark {
    let options = LarkOptions {
        parser: Some(parser),
        maybe_placeholders: Some(false),
        ..LarkOptions::default()
    };
    Lark::from_lark_source(grammar, options).expect("build the Hyperlark parser")
}

/// Earley with the `basic` lexer, for the ambiguous workloads, C and ATIS.
fn hyperlark_ambig(grammar: &str, ambiguity: Ambiguity) -> Lark {
    let options = LarkOptions {
        parser: Some(ParserKind::Earley),
        lexer: LexerSpec::Basic,
        ambiguity,
        maybe_placeholders: Some(false),
        ..LarkOptions::default()
    };
    Lark::from_lark_source(grammar, options).expect("build the Hyperlark parser")
}

fn main() {
    harness::child(|run| {
        let w = JsonWorkload::load();
        let hl = hyperlark(&w.grammar, ParserKind::Lalr);
        let hl_earley = hyperlark(&w.grammar, ParserKind::Earley);
        w.row(run, "hyperlark", |t| hl.parse_sink(t, None, &mut json::JsonValue).unwrap().expect("a value, not a hole"));
        w.row(run, "hyperlark-tree", |t| hl.parse(t).unwrap().fold(&mut json::JsonValue));
        w.row(run, "hyperlark-earley", |t| hl_earley.parse(t).unwrap().fold(&mut json::JsonValue));
        #[cfg(feature = "source")]
        {
            let core = json::core::JsonIds::new(&w.grammar);
            w.row(run, "hyperlark-core-fold", |t| core.parse(t));
        }

        let w = CalcWorkload::load();
        let hc = hyperlark(&w.grammar, ParserKind::Lalr);
        let hc_earley = hyperlark(&w.grammar, ParserKind::Earley);
        w.row(run, "hyperlark", |l| hc.parse_sink(l, None, &mut calc::CalcValue).unwrap().expect("a value, not a hole"));
        w.row(run, "hyperlark-tree", |l| hc.parse(l).unwrap().fold(&mut calc::CalcValue));
        w.row(run, "hyperlark-earley", |l| hc_earley.parse(l).unwrap().fold(&mut calc::CalcValue));
        #[cfg(feature = "source")]
        {
            let core = calc::core::CalcIds::new(&w.grammar);
            w.row(run, "hyperlark-core-fold", |l| core.parse(l));
        }

        let w = AmbigWorkload::load();
        let every = hyperlark_ambig(&w.grammar, Ambiguity::Explicit);
        let resolve = hyperlark_ambig(&w.grammar, Ambiguity::Resolve);
        w.every_parse_row(run, "hyperlark", |l| every.parse(l).unwrap().fold(&mut ambig::EveryValue));
        w.resolve_row(run, "hyperlark", |l| resolve.parse(l).unwrap().fold(&mut ambig::TheParse));

        let w = CWorkload::load();
        let resolve = hyperlark_ambig(&w.trees.grammar, Ambiguity::Resolve);
        w.resolve_row(run, "hyperlark", |t| resolve.parse(t).unwrap().fold(&mut tree::TheParse));

        let w = AtisWorkload::load();
        let every = hyperlark_ambig(&w.trees.grammar, Ambiguity::Explicit);
        let resolve = hyperlark_ambig(&w.trees.grammar, Ambiguity::Resolve);
        w.every_parse_row(run, "hyperlark", |s| every.parse(s).unwrap().fold(&mut tree::EveryParse));
        w.resolve_row(run, "hyperlark", |s| resolve.parse(s).unwrap().fold(&mut tree::TheParse));
    });
}

#[cfg(test)]
mod tests {
    use harness::{edge_case_value, EDGE_CASE_INPUT};

    #[test]
    fn reads_the_json_edge_cases() {
        let grammar = harness::read(&harness::root().join("inputs/grammars/json.lark"));
        let hl = super::hyperlark(&grammar, hyperlark::ParserKind::Lalr);
        let hl_earley = super::hyperlark(&grammar, hyperlark::ParserKind::Earley);
        let input = EDGE_CASE_INPUT;
        let got = [
            ("hyperlark", hl.parse_sink(input, None, &mut super::json::JsonValue).unwrap().expect("a value")),
            ("hyperlark-tree", hl.parse(input).unwrap().fold(&mut super::json::JsonValue)),
            ("hyperlark-earley", hl_earley.parse(input).unwrap().fold(&mut super::json::JsonValue)),
        ];
        for (lib, v) in got {
            assert!(v == edge_case_value(), "{lib}: {v:?}");
        }
    }
}
