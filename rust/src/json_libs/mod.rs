//! The JSON workload: every library builds the same `Json` value from
//! json_large.json, which must equal nom's and whose digest must match
//! inputs/expected.json.
use std::hint::black_box;
use std::path::Path;

use ::hyperlark::ParserKind;

use crate::{read, Run};

mod chumsky;
mod hyperlark;
mod lalrpop;
mod nom;
mod pest;
mod tree_sitter;

#[derive(Debug, Clone)]
pub enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>), // source order preserved; keys are the unescaped strings
}

/// Equal values, with numbers compared by `same`.
impl PartialEq for Json {
    fn eq(&self, other: &Json) -> bool {
        match (self, other) {
            (Json::Null, Json::Null) => true,
            (Json::Bool(a), Json::Bool(b)) => a == b,
            (Json::Num(a), Json::Num(b)) => crate::same(*a, *b),
            (Json::Str(a), Json::Str(b)) => a == b,
            (Json::Arr(a), Json::Arr(b)) => a == b,
            (Json::Obj(a), Json::Obj(b)) => a == b,
            _ => false,
        }
    }
}

/// Unescape the INNER contents of a JSON string (between the quotes), for every
/// row that doesn't unescape on its own.
/// Handles the standard escapes (`\" \\ \/ \b \f \n \r \t \uXXXX`).
fn unescape_inner(inner: &str) -> String {
    let mut out = String::with_capacity(inner.len());
    let mut chars = inner.chars();
    while let Some(c) = chars.next() {
        if c != '\\' {
            out.push(c);
            continue;
        }
        match chars.next().expect("dangling escape in JSON string") {
            '"' => out.push('"'),
            '\\' => out.push('\\'),
            '/' => out.push('/'),
            'b' => out.push('\u{08}'),
            'f' => out.push('\u{0C}'),
            'n' => out.push('\n'),
            'r' => out.push('\r'),
            't' => out.push('\t'),
            'u' => {
                let hex: String =
                    (0..4).map(|_| chars.next().expect("\\u needs 4 hex digits")).collect();
                let unit = u32::from_str_radix(&hex, 16).expect("valid hex after \\u");
                // A surrogate has no char of its own: with a low surrogate
                // escaped after it, the two are one char; alone, U+FFFD.
                let c = char::from_u32(unit).unwrap_or_else(|| {
                    let rest = chars.as_str();
                    let lo = rest.strip_prefix("\\u").and_then(|r| r.get(..4));
                    match lo.and_then(|h| u32::from_str_radix(h, 16).ok()).and_then(|lo| surrogate_pair(unit, lo)) {
                        Some(c) => {
                            chars = rest[6..].chars();
                            c
                        }
                        None => '\u{FFFD}',
                    }
                });
                out.push(c);
            }
            other => panic!("unknown JSON escape \\{other}"),
        }
    }
    out
}

/// The char that a UTF-16 surrogate pair, such as `\uD83D\uDE00`, encodes.
fn surrogate_pair(hi: u32, lo: u32) -> Option<char> {
    char::decode_utf16([hi as u16, lo as u16]).next()?.ok()
}

/// Unescape a JSON string token WITH its surrounding quotes (`"..."`) → its value.
fn json_str(quoted: &str) -> String {
    unescape_inner(&quoted[1..quoted.len() - 1])
}

/// The sum of every number in a JSON value, each truncated to an integer.
fn digest(v: &Json) -> f64 {
    match v {
        Json::Num(n) => n.trunc(),
        Json::Arr(items) => items.iter().map(digest).sum(),
        Json::Obj(members) => members.iter().map(|(_, v)| digest(v)).sum(),
        _ => 0.0,
    }
}

pub fn rows(run: &mut Run, inputs: &Path, expected: &serde_json::Value) {
    // JSON: every library builds the same `Json` value.
    let input = read(&inputs.join("json_large.json"));
    let want = expected["json_large.json"]["digest"].as_f64().unwrap();
    let json_grammar = read(&inputs.join("grammars/json.lark"));
    let hl = crate::hyperlark(&json_grammar, ParserKind::Lalr);
    let hl_earley = crate::hyperlark(&json_grammar, ParserKind::Earley);
    let cp = chumsky::make();
    let mut tsp = tree_sitter::new_parser();
    let ljp = lalrpop::builtin::JsonParser::new();
    let ljlp = lalrpop::with_logos::JsonParser::new();
    let reference = nom::parse(&input);
    let check = |v: Json| -> Result<(), String> {
        if digest(&v) != want {
            Err(format!("digest {} where inputs/expected.json has {want}", digest(&v)))
        } else if v != reference {
            Err("a different value from nom's".into())
        } else {
            Ok(())
        }
    };
    let n = input.len();
    // Hyperlark's LALR parser by two routes: `hyperlark` computes the value
    // during the parse and builds no tree; `hyperlark-tree` builds the tree,
    // then folds it.
    let ok = check(hl.parse_sink(&input, None, &mut hyperlark::JsonValue).unwrap().expect("a value, not a hole"));
    run.row("json", "hyperlark", n, 1, ok, || {
        black_box(hl.parse_sink(&input, None, &mut hyperlark::JsonValue).unwrap());
    });
    let ok = check(hl.parse(&input).unwrap().fold(&mut hyperlark::JsonValue));
    run.row("json", "hyperlark-tree", n, 1, ok, || {
        black_box(hl.parse(&input).unwrap().fold(&mut hyperlark::JsonValue));
    });
    let ok = check(hl_earley.parse(&input).unwrap().fold(&mut hyperlark::JsonValue));
    run.row("json", "hyperlark-earley", n, 1, ok, || {
        black_box(hl_earley.parse(&input).unwrap().fold(&mut hyperlark::JsonValue));
    });
    #[cfg(feature = "source")]
    {
        let core = hyperlark::core::JsonIds::new(&json_grammar);
        run.row("json", "hyperlark-core-fold", n, 1, check(core.parse(&input)), || {
            black_box(core.parse(&input));
        });
    }
    run.row("json", "pest", n, 1, check(pest::parse(&input)), || {
        black_box(pest::parse(&input));
    });
    run.row("json", "nom", n, 1, check(nom::parse(&input)), || {
        black_box(nom::parse(&input));
    });
    run.row("json", "chumsky", n, 1, check(chumsky::run(&cp, &input)), || {
        black_box(chumsky::run(&cp, &input));
    });
    let ok = check(tree_sitter::parse(&mut tsp, &input));
    run.row("json", "tree-sitter", n, 1, ok, || {
        black_box(tree_sitter::parse(&mut tsp, &input));
    });
    run.row("json", "lalrpop-builtin-lexer", n, 1, check(lalrpop::parse_builtin(&ljp, &input)), || {
        black_box(lalrpop::parse_builtin(&ljp, &input));
    });
    run.row("json", "lalrpop-logos-lexer", n, 1, check(lalrpop::parse_logos(&ljlp, &input)), || {
        black_box(lalrpop::parse_logos(&ljlp, &input));
    });
}

#[cfg(test)]
mod tests {
    use super::{chumsky, hyperlark, json_str, lalrpop, nom, pest, tree_sitter, Json};

    #[test]
    fn json_parsers_agree_on_edge_cases() {
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf();
        let grammar = std::fs::read_to_string(root.join("inputs/grammars/json.lark")).unwrap();
        let hl = crate::hyperlark(&grammar, ::hyperlark::ParserKind::Lalr);
        let hl_earley = crate::hyperlark(&grammar, ::hyperlark::ParserKind::Earley);
        let cp = chumsky::make();
        let mut tsp = tree_sitter::new_parser();
        let ljp = lalrpop::builtin::JsonParser::new();
        let ljlp = lalrpop::with_logos::JsonParser::new();
        let input = r#"{"": "", "a": [ ], "b": { }, "c": ["", "x\"y", -1.5e2, true, false, null, {"": 0}], "\u00e9": "\ud83d\ude00"}"#;
        let s = |t: &str| Json::Str(t.to_owned());
        let want = Json::Obj(vec![
            (String::new(), s("")),
            ("a".into(), Json::Arr(vec![])),
            ("b".into(), Json::Obj(vec![])),
            ("c".into(), Json::Arr(vec![s(""), s("x\"y"), Json::Num(-150.0), Json::Bool(true), Json::Bool(false), Json::Null,
                                       Json::Obj(vec![(String::new(), Json::Num(0.0))])])),
            ("\u{e9}".into(), s("\u{1F600}")),
        ]);
        let got = [
            ("nom", nom::parse(input)),
            ("hyperlark", hl.parse_sink(input, None, &mut hyperlark::JsonValue).unwrap().expect("a value")),
            ("hyperlark-tree", hl.parse(input).unwrap().fold(&mut hyperlark::JsonValue)),
            ("hyperlark-earley", hl_earley.parse(input).unwrap().fold(&mut hyperlark::JsonValue)),
            ("pest", pest::parse(input)),
            ("chumsky", chumsky::run(&cp, input)),
            ("tree-sitter", tree_sitter::parse(&mut tsp, input)),
            ("lalrpop-builtin-lexer", lalrpop::parse_builtin(&ljp, input)),
            ("lalrpop-logos-lexer", lalrpop::parse_logos(&ljlp, input)),
        ];
        for (lib, v) in got {
            assert!(v == want, "{lib}: {v:?}");
        }
    }

    #[test]
    fn nom_rejects_escapes_that_json_has_not() {
        for bad in [r#""\a""#, r#""\0""#, r#""\x41""#] {
            assert!(std::panic::catch_unwind(|| nom::parse(bad)).is_err(), "{bad}");
        }
    }

    #[test]
    fn json_strings_decode_surrogate_pairs() {
        let cp = chumsky::make();
        for (quoted, want) in [
            (r#""\u00e9""#, "\u{e9}"),
            (r#""\uD83D\uDE00""#, "\u{1F600}"),
            (r#""a\ud83d\ude00b""#, "a\u{1F600}b"),
            (r#""\uD800""#, "\u{FFFD}"),
            (r#""\uDE00""#, "\u{FFFD}"),
            (r#""\uD83D\u0041""#, "\u{FFFD}A"),
            (r#""\uD83D\uD83D\uDE00""#, "\u{FFFD}\u{1F600}"),
        ] {
            assert_eq!(json_str(quoted), want, "json_str {quoted}");
            match chumsky::run(&cp, quoted) {
                Json::Str(s) => assert_eq!(s, want, "chumsky {quoted}"),
                other => panic!("chumsky {quoted}: {other:?}"),
            }
        }
    }
}
