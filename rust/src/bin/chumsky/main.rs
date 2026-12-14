//! chumsky's row: JSON only.
mod json;

fn main() {
    harness::child(|run| {
        let p = json::make();
        harness::JsonWorkload::load().row(run, "chumsky", |t| json::run(&p, t));
    });
}

#[cfg(test)]
mod tests {
    use harness::Json;

    #[test]
    fn reads_the_json_edge_cases() {
        let v = super::json::run(&super::json::make(), harness::EDGE_CASE_INPUT);
        assert!(v == harness::edge_case_value(), "{v:?}");
    }

    #[test]
    fn decodes_surrogate_pairs() {
        let p = super::json::make();
        for (quoted, want) in harness::SURROGATE_CASES {
            match super::json::run(&p, quoted) {
                Json::Str(s) => assert_eq!(s, want, "{quoted}"),
                other => panic!("{quoted}: {other:?}"),
            }
        }
    }
}
