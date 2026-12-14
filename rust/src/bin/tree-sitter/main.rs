//! tree-sitter's rows: JSON, with tree-sitter-json's grammar, and
//! ambig_resolve, with a grammar of ours (ambig.rs).
mod ambig;
mod json;

fn main() {
    harness::child(|run| {
        let mut p = json::new_parser();
        harness::JsonWorkload::load().row(run, "tree-sitter", |t| json::parse(&mut p, t));
        let mut p = ambig::new_parser();
        harness::AmbigWorkload::load().resolve_row(run, "tree-sitter", |l| ambig::parse(&mut p, l));
    });
}

#[cfg(test)]
mod tests {
    #[test]
    fn reads_the_json_edge_cases() {
        let v = super::json::parse(&mut super::json::new_parser(), harness::EDGE_CASE_INPUT);
        assert!(v == harness::edge_case_value(), "{v:?}");
    }
}
