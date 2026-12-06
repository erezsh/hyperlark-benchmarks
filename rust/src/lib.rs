//! What every library's binary shares: the timing, the row format, and the
//! workloads' inputs and checks. Each library is timed in a binary of its
//! own (src/bin/<library>/), so no library's code changes how the compiler
//! builds another's; src/main.rs runs them and merges their rows.
use std::path::{Path, PathBuf};
use std::time::Instant;

pub const WARMUP: usize = 10;
pub const RUNS: usize = 50;
/// Workloads that take seconds a run for some libraries, and their counts.
pub const SLOW_WORKLOADS: [&str; 3] = ["c", "atis", "atis_resolve"];
pub const SLOW_WARMUP: usize = 1;
pub const SLOW_RUNS: usize = 5;

/// The wall time in seconds of each of `runs` calls after `warmup`.
fn timed(warmup: usize, runs: usize, mut f: impl FnMut()) -> Vec<f64> {
    for _ in 0..warmup {
        f();
    }
    (0..runs)
        .map(|_| {
            let t0 = Instant::now();
            f();
            t0.elapsed().as_secs_f64()
        })
        .collect()
}

/// The median of sorted values: the middle one, or the mean of the two middle ones.
fn median(s: &[f64]) -> f64 {
    let n = s.len();
    if n % 2 == 1 { s[n / 2] } else { (s[n / 2 - 1] + s[n / 2]) / 2.0 }
}

/// Exactly the same float, or both NaN: every library and the reference do the
/// same IEEE operations in the same order.
pub fn same(a: f64, b: f64) -> bool {
    a.to_bits() == b.to_bits() || (a.is_nan() && b.is_nan())
}

pub struct Run {
    rows: Vec<serde_json::Value>,
    failed: Vec<String>,
}

impl Run {
    pub fn row(&mut self, workload: &str, lib: &str, bytes: usize, targets: usize, ok: Result<(), String>, f: impl FnMut()) {
        if let Err(why) = ok {
            eprintln!("{workload:13} {lib:22} WRONG RESULT, not timed");
            self.failed.push(format!("{workload}/{lib}: {why}"));
            return;
        }
        let samples = if SLOW_WORKLOADS.contains(&workload) { timed(SLOW_WARMUP, SLOW_RUNS, f) } else { timed(WARMUP, RUNS, f) };
        let mut sorted = samples.clone();
        sorted.sort_by(f64::total_cmp);
        eprintln!("{workload:13} {lib:22} {:9.3} ms", sorted[0] * 1e3);
        self.rows.push(serde_json::json!({
            "workload": workload, "lib": lib, "metric": "parse", "bytes": bytes, "targets": targets,
            "best_s": sorted[0], "median_s": median(&sorted), "samples_s": samples,
        }));
    }
}

/// A library's binary: `rows` times its rows, and the rows and failures go to
/// stdout as one JSON pair, `[rows, failed]`, which src/main.rs reads back as
/// [`ChildOutput`]. Progress goes to stderr.
pub fn child(rows: impl FnOnce(&mut Run)) {
    let mut run = Run { rows: Vec::new(), failed: Vec::new() };
    rows(&mut run);
    let out: ChildOutput = (run.rows, run.failed);
    println!("{}", serde_json::to_string(&out).unwrap());
}

/// What a library's binary prints: its rows, and its failures.
pub type ChildOutput = (Vec<serde_json::Value>, Vec<String>);

/// The checkout's root: inputs/ and rust/Cargo.lock are under it.
pub fn root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf()
}

pub fn read(path: &Path) -> String {
    std::fs::read_to_string(path).unwrap_or_else(|e| panic!("read {}: {e}", path.display()))
}

fn expected() -> serde_json::Value {
    serde_json::from_str(&read(&root().join("inputs/expected.json"))).unwrap()
}

// ------------------------------------------------------------------ JSON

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
            (Json::Num(a), Json::Num(b)) => same(*a, *b),
            (Json::Str(a), Json::Str(b)) => a == b,
            (Json::Arr(a), Json::Arr(b)) => a == b,
            (Json::Obj(a), Json::Obj(b)) => a == b,
            _ => false,
        }
    }
}

/// serde_json reads the reference value: every member of an object, in source
/// order, duplicate keys included, as every library's `Json` keeps them.
impl<'de> serde::Deserialize<'de> for Json {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<Json, D::Error> {
        use serde::de::{MapAccess, SeqAccess, Visitor};
        struct V;
        impl<'de> Visitor<'de> for V {
            type Value = Json;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("a JSON value")
            }
            fn visit_unit<E>(self) -> Result<Json, E> {
                Ok(Json::Null)
            }
            fn visit_bool<E>(self, b: bool) -> Result<Json, E> {
                Ok(Json::Bool(b))
            }
            // An integer converts exactly, or rounds as parsing its text would.
            fn visit_i64<E>(self, n: i64) -> Result<Json, E> {
                Ok(Json::Num(n as f64))
            }
            fn visit_u64<E>(self, n: u64) -> Result<Json, E> {
                Ok(Json::Num(n as f64))
            }
            fn visit_f64<E>(self, n: f64) -> Result<Json, E> {
                Ok(Json::Num(n))
            }
            fn visit_str<E>(self, s: &str) -> Result<Json, E> {
                Ok(Json::Str(s.to_owned()))
            }
            fn visit_seq<A: SeqAccess<'de>>(self, mut a: A) -> Result<Json, A::Error> {
                let mut items = Vec::new();
                while let Some(v) = a.next_element()? {
                    items.push(v);
                }
                Ok(Json::Arr(items))
            }
            fn visit_map<A: MapAccess<'de>>(self, mut a: A) -> Result<Json, A::Error> {
                let mut members = Vec::new();
                while let Some(m) = a.next_entry()? {
                    members.push(m);
                }
                Ok(Json::Obj(members))
            }
        }
        d.deserialize_any(V)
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
pub fn surrogate_pair(hi: u32, lo: u32) -> Option<char> {
    char::decode_utf16([hi as u16, lo as u16]).next()?.ok()
}

/// Unescape a JSON string token WITH its surrounding quotes (`"..."`) → its value.
pub fn json_str(quoted: &str) -> String {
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

/// The JSON workload: every library builds the same `Json` value from
/// json_large.json, which must equal serde_json's and whose digest must match
/// inputs/expected.json.
pub struct JsonWorkload {
    pub input: String,
    pub grammar: String,
    want: f64,
    reference: Json,
}

impl JsonWorkload {
    pub fn load() -> JsonWorkload {
        let input = read(&root().join("inputs/json_large.json"));
        let reference = serde_json::from_str(&input).expect("serde_json reads json_large.json");
        JsonWorkload {
            want: expected()["json_large.json"]["digest"].as_f64().unwrap(),
            grammar: read(&root().join("inputs/grammars/json.lark")),
            input,
            reference,
        }
    }

    pub fn check(&self, v: Json) -> Result<(), String> {
        let want = self.want;
        if digest(&v) != want {
            Err(format!("digest {} where inputs/expected.json has {want}", digest(&v)))
        } else if v != self.reference {
            Err("a different value from serde_json's".into())
        } else {
            Ok(())
        }
    }

    /// Times one row: `parse` runs once to be checked, then in the timed loop.
    pub fn row(&self, run: &mut Run, lib: &str, mut parse: impl FnMut(&str) -> Json) {
        let ok = self.check(parse(&self.input));
        run.row("json", lib, self.input.len(), 1, ok, || {
            std::hint::black_box(parse(&self.input));
        });
    }
}

/// An input that every JSON library must read as `edge_case_value()`: empty
/// strings, arrays and objects, escapes, an exponent, and a surrogate pair.
pub const EDGE_CASE_INPUT: &str =
    r#"{"": "", "a": [ ], "b": { }, "c": ["", "x\"y", -1.5e2, true, false, null, {"": 0}], "\u00e9": "\ud83d\ude00"}"#;

pub fn edge_case_value() -> Json {
    let s = |t: &str| Json::Str(t.to_owned());
    Json::Obj(vec![
        (String::new(), s("")),
        ("a".into(), Json::Arr(vec![])),
        ("b".into(), Json::Obj(vec![])),
        ("c".into(), Json::Arr(vec![s(""), s("x\"y"), Json::Num(-150.0), Json::Bool(true), Json::Bool(false), Json::Null,
                                   Json::Obj(vec![(String::new(), Json::Num(0.0))])])),
        ("\u{e9}".into(), s("\u{1F600}")),
    ])
}

/// Quoted JSON strings with surrogate escapes, and the value of each.
pub const SURROGATE_CASES: [(&str, &str); 7] = [
    (r#""\u00e9""#, "\u{e9}"),
    (r#""\uD83D\uDE00""#, "\u{1F600}"),
    (r#""a\ud83d\ude00b""#, "a\u{1F600}b"),
    (r#""\uD800""#, "\u{FFFD}"),
    (r#""\uDE00""#, "\u{FFFD}"),
    (r#""\uD83D\u0041""#, "\u{FFFD}A"),
    (r#""\uD83D\uD83D\uDE00""#, "\u{FFFD}\u{1F600}"),
];

// ------------------------------------------------------------------ calc

/// The calc workload: one parse per line of calc_large.txt, each to its value,
/// which must match inputs/expected.json.
pub struct CalcWorkload {
    text: String,
    pub grammar: String,
    answers: Vec<f64>,
}

impl CalcWorkload {
    pub fn load() -> CalcWorkload {
        let answers = expected()["calc_large.txt"]["answers"]
            .as_array()
            .unwrap()
            .iter()
            .map(|a| a.as_f64().unwrap_or_else(|| a.as_str().unwrap().parse().unwrap()))
            .collect();
        CalcWorkload {
            text: read(&root().join("inputs/calc_large.txt")),
            grammar: read(&root().join("inputs/grammars/calc.lark")),
            answers,
        }
    }

    pub fn lines(&self) -> Vec<&str> {
        self.text.lines().filter(|l| !l.trim().is_empty()).collect()
    }

    pub fn check(&self, got: Vec<f64>) -> Result<(), String> {
        let answers = &self.answers;
        let bad = got.iter().zip(answers).filter(|(g, w)| !same(**g, **w)).count() + got.len().abs_diff(answers.len());
        if bad == 0 { Ok(()) } else { Err(format!("{bad} of {} answers differ from inputs/expected.json", answers.len())) }
    }

    /// Times one row: `parse` runs on every line once to be checked, then in
    /// the timed loop.
    pub fn row(&self, run: &mut Run, lib: &str, mut parse: impl FnMut(&str) -> f64) {
        let lines = self.lines();
        let ok = self.check(lines.iter().map(|l| parse(l)).collect());
        let n = lines.iter().map(|l| l.len()).sum();
        run.row("calc", lib, n, lines.len(), ok, || {
            for l in &lines {
                std::hint::black_box(parse(l));
            }
        });
    }
}

// ------------------------------------------------------------------ ambiguous

/// One parse of an ambig.txt line: a number, or an operator with its two
/// operands.
#[derive(Debug, Clone, PartialEq)]
pub enum Expr {
    Num(i64),
    Op(char, Box<Expr>, Box<Expr>),
}

impl Expr {
    pub fn op(op: char, left: Expr, right: Expr) -> Expr {
        Expr::Op(op, Box::new(left), Box::new(right))
    }

    /// Its numbers and operators, left to right.
    fn spelled(&self, out: &mut Vec<String>) {
        match self {
            Expr::Num(n) => out.push(n.to_string()),
            Expr::Op(op, l, r) => {
                l.spelled(out);
                out.push(op.to_string());
                r.spelled(out);
            }
        }
    }
}

/// Every sum or product of a value of `a` with a value of `b`.
pub fn cross(a: &[i64], b: &[i64], op: char) -> Vec<i64> {
    let mut out = Vec::with_capacity(a.len() * b.len());
    for &x in a {
        for &y in b {
            out.push(if op == '+' { x + y } else { x * y });
        }
    }
    out
}

/// Whether each result is a parse of its line: its numbers and operators,
/// read left to right, are the line's.
pub fn check_resolve(lines: &[&str], got: &[Expr]) -> Result<(), String> {
    let bad = lines
        .iter()
        .zip(got)
        .filter(|(l, e)| {
            let mut spelled = Vec::new();
            e.spelled(&mut spelled);
            spelled != l.split_whitespace().collect::<Vec<_>>()
        })
        .count()
        + lines.len().abs_diff(got.len());
    if bad == 0 { Ok(()) } else { Err(format!("{bad} of {} results are not a parse of their line", lines.len())) }
}

/// The ambiguous workloads, on ambig.txt with ambig.lark, which gives `+` and
/// `*` no precedence and no associativity: a line with n operators has one
/// parse for each way to bracket them. `ambig` returns the value of every
/// parse of each line, which must match inputs/expected.json once sorted.
/// `ambig_resolve` returns the one parse that the library chooses. Which one
/// it chooses is up to the library, so the check is that it is a parse of
/// its line: its numbers and operators, read left to right, are the line's.
pub struct AmbigWorkload {
    text: String,
    pub grammar: String,
    values: Vec<Vec<i64>>,
}

impl AmbigWorkload {
    pub fn load() -> AmbigWorkload {
        let values = expected()["ambig.txt"]["values"]
            .as_array()
            .unwrap()
            .iter()
            .map(|vs| vs.as_array().unwrap().iter().map(|v| v.as_i64().unwrap()).collect())
            .collect();
        AmbigWorkload {
            text: read(&root().join("inputs/ambig.txt")),
            grammar: read(&root().join("inputs/grammars/ambig.lark")),
            values,
        }
    }

    pub fn lines(&self) -> Vec<&str> {
        self.text.lines().filter(|l| !l.trim().is_empty()).collect()
    }

    /// Each line's sorted values against inputs/expected.json.
    pub fn check_every(&self, got: &[Vec<i64>]) -> Result<(), String> {
        let bad = got.iter().zip(&self.values).filter(|(g, w)| g != w).count() + got.len().abs_diff(self.values.len());
        if bad == 0 { Ok(()) } else { Err(format!("{bad} of {} lines differ from inputs/expected.json", self.values.len())) }
    }

    fn bytes(&self) -> usize {
        self.lines().iter().map(|l| l.len()).sum()
    }

    /// The `ambig` row: `parse` returns the values of every parse of a line,
    /// in any order. The row sorts them, in the timed loop too, as the other
    /// legs do.
    /// A line lives as long as the workload, for a parser that borrows its
    /// input for as long as it lives (rustemo's).
    pub fn every_parse_row<'a>(&'a self, run: &mut Run, lib: &str, mut parse: impl FnMut(&'a str) -> Vec<i64>) {
        let lines = self.lines();
        let mut sorted = |l: &'a str| {
            let mut v = parse(l);
            v.sort_unstable();
            v
        };
        let ok = self.check_every(&lines.iter().map(|&l| sorted(l)).collect::<Vec<_>>());
        run.row("ambig", lib, self.bytes(), lines.len(), ok, || {
            for l in &lines {
                std::hint::black_box(sorted(l));
            }
        });
    }

    /// The `ambig_resolve` row: `parse` returns the parse of a line that the
    /// library chooses.
    pub fn resolve_row<'a>(&'a self, run: &mut Run, lib: &str, mut parse: impl FnMut(&'a str) -> Expr) {
        let lines = self.lines();
        let ok = check_resolve(&lines, &lines.iter().map(|&l| parse(l)).collect::<Vec<_>>());
        run.row("ambig_resolve", lib, self.bytes(), lines.len(), ok, || {
            for l in &lines {
                std::hint::black_box(parse(l));
            }
        });
    }
}

// ------------------------------------------------------------------ parse trees

/// A parse tree: a symbol and its children. A token is a node with no
/// children, under the node of its terminal.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct Node {
    pub symbol: String,
    pub kids: Vec<Node>,
}

impl Node {
    pub fn new(symbol: impl Into<String>, kids: Vec<Node>) -> Node {
        Node { symbol: symbol.into(), kids }
    }

    /// A token's node under its terminal's.
    pub fn token(terminal: impl Into<String>, text: impl Into<String>) -> Node {
        Node::new(terminal, vec![Node::new(text, Vec::new())])
    }
}

/// What the workloads whose results are parse trees share. Their files are
/// in inputs/<name>/, written by tools/<name>.py: the grammar in the form
/// each library reads, and <name>.json, with the rules, the texts and each
/// text's tokens.
pub struct TreeWorkload {
    /// For Hyperlark: <name>.lark.
    pub grammar: String,
    /// For bnf: each terminal's name with a blank after it.
    pub bnf: String,
    /// Each text, and its tokens as (terminal, text).
    texts: Vec<(String, Vec<(String, String)>)>,
    start: String,
    /// The rules, each as (name, symbols), sorted by name.
    rule_list: Vec<(String, Vec<String>)>,
    rules: std::collections::HashSet<(String, Vec<String>)>,
}

fn string(v: &serde_json::Value) -> String {
    v.as_str().unwrap().to_owned()
}

impl TreeWorkload {
    /// The workload, and the rest of what its JSON file holds.
    fn load(name: &str) -> (TreeWorkload, serde_json::Value) {
        let file = |ext: &str| read(&root().join(format!("inputs/{name}/{name}.{ext}")));
        let d: serde_json::Value = serde_json::from_str(&file("json")).unwrap();
        let rule_list: Vec<(String, Vec<String>)> = d["rules"]
            .as_object()
            .unwrap()
            .iter()
            .flat_map(|(lhs, alts)| {
                alts.as_array().unwrap().iter().map(move |a| (lhs.clone(), a.as_array().unwrap().iter().map(string).collect()))
            })
            .collect();
        let texts = d["texts"]
            .as_array()
            .unwrap()
            .iter()
            .map(|x| (string(&x[0]), x[1].as_array().unwrap().iter().map(|t| (string(&t[0]), string(&t[1]))).collect()))
            .collect();
        let trees = TreeWorkload {
            grammar: file("lark"),
            bnf: file("bnf"),
            texts,
            start: string(&d["start"]),
            rules: rule_list.iter().cloned().collect(),
            rule_list,
        };
        (trees, d)
    }

    pub fn texts(&self) -> Vec<&str> {
        self.texts.iter().map(|(text, _)| text.as_str()).collect()
    }

    pub fn start(&self) -> &str {
        &self.start
    }

    /// Whether `symbol` is a rule's name, not a terminal's.
    fn is_rule(&self, symbol: &str) -> bool {
        self.rule_list.binary_search_by(|(lhs, _)| lhs.as_str().cmp(symbol)).is_ok()
    }

    /// The rules, each as (name, symbols), sorted by name.
    pub fn rules(&self) -> &[(String, Vec<String>)] {
        &self.rule_list
    }

    /// The names of the terminals that the rules use, sorted.
    pub fn terminals(&self) -> std::collections::BTreeSet<&str> {
        self.rule_list.iter().flat_map(|(_, symbols)| symbols).map(String::as_str).filter(|s| !self.is_rule(s)).collect()
    }

    fn bytes(&self) -> usize {
        self.texts.iter().map(|(text, _)| text.len()).sum()
    }

    /// Whether `tree` is a parse of the text whose tokens are `tokens`: its
    /// root is the start symbol, each node and its children's symbols are a
    /// rule, and its tokens, read left to right, are the text's.
    fn is_parse(&self, tree: &Node, tokens: &[(String, String)]) -> bool {
        fn ok<'t>(w: &TreeWorkload, n: &'t Node, seen: &mut Vec<(&'t str, &'t str)>) -> bool {
            match n.kids.as_slice() {
                [] => false,
                [token] if token.kids.is_empty() => {
                    seen.push((&n.symbol, &token.symbol));
                    !w.is_rule(&n.symbol)
                }
                kids => {
                    let rule = (n.symbol.clone(), kids.iter().map(|k| k.symbol.clone()).collect());
                    w.rules.contains(&rule) && kids.iter().all(|k| ok(w, k, seen))
                }
            }
        }
        let mut seen = Vec::new();
        tree.symbol == self.start
            && ok(self, tree, &mut seen)
            && seen.into_iter().eq(tokens.iter().map(|(k, t)| (k.as_str(), t.as_str())))
    }

    /// Whether each text's result passes `ok`, which gets the text's number
    /// and its tokens too.
    fn check<T>(&self, got: &[T], ok: impl Fn(&T, usize, &[(String, String)]) -> bool) -> Result<(), String> {
        let bad = got.iter().zip(&self.texts).enumerate().filter(|(i, (t, (_, tokens)))| !ok(t, *i, tokens)).count()
            + got.len().abs_diff(self.texts.len());
        if bad == 0 { Ok(()) } else { Err(format!("{bad} of {} results are wrong", self.texts.len())) }
    }

    /// One parse of each text.
    fn check_chosen(&self, got: &[Node]) -> Result<(), String> {
        self.check(got, |tree, _, tokens| self.is_parse(tree, tokens))
    }

    /// A row: `parse` returns the result for a text, and `check` reads the
    /// results. A text lives as long as the workload, for a parser that
    /// borrows its input for as long as it lives (rustemo's).
    fn row<'a, T>(&'a self, run: &mut Run, name: &str, lib: &str, check: impl Fn(&[T]) -> Result<(), String>, mut parse: impl FnMut(&'a str) -> T) {
        let texts = self.texts();
        let ok = check(&texts.iter().map(|&t| parse(t)).collect::<Vec<_>>());
        run.row(name, lib, self.bytes(), texts.len(), ok, || {
            for t in &texts {
                std::hint::black_box(parse(t));
            }
        });
    }
}

// ------------------------------------------------------------------ ATIS

/// The ATIS workloads, on the grammar and sentences that tools/atis.py writes
/// to inputs/atis/. `atis` returns every parse of each sentence, each a tree
/// of its own: as many as the number published with the sentence, all
/// different, and all parses of the sentence under the grammar.
/// `atis_resolve` returns the one parse that the library chooses. The
/// grammar's terminals are the word categories.
pub struct AtisWorkload {
    pub trees: TreeWorkload,
    /// The number of parses of each sentence.
    parses: Vec<usize>,
    /// Each word's category.
    pub category: std::collections::BTreeMap<String, String>,
}

impl AtisWorkload {
    pub fn load() -> AtisWorkload {
        let (trees, d) = TreeWorkload::load("atis");
        let category = d["lexicon"]
            .as_object()
            .unwrap()
            .iter()
            .flat_map(|(c, words)| words.as_array().unwrap().iter().map(move |w| (string(w), c.clone())))
            .collect();
        let parses = d["parses"].as_array().unwrap().iter().map(|n| n.as_u64().unwrap() as usize).collect();
        AtisWorkload { trees, parses, category }
    }

    /// (category, word) for each word of a sentence, for the libraries that
    /// read tokens.
    pub fn tokens<'t>(&'t self, sentence: &'t str) -> Vec<(&'t str, &'t str)> {
        sentence.split_whitespace().map(|w| (self.category[w].as_str(), w)).collect()
    }

    fn check_every(&self, got: &[Vec<Node>]) -> Result<(), String> {
        self.trees.check(got, |trees, i, tokens| {
            trees.len() == self.parses[i]
                && trees.iter().collect::<std::collections::HashSet<_>>().len() == trees.len()
                && trees.iter().all(|t| self.trees.is_parse(t, tokens))
        })
    }

    /// The `atis` row: `parse` returns every parse of a sentence.
    pub fn every_parse_row<'a>(&'a self, run: &mut Run, lib: &str, parse: impl FnMut(&'a str) -> Vec<Node>) {
        self.trees.row(run, "atis", lib, |got| self.check_every(got), parse);
    }

    /// The `atis_resolve` row: `parse` returns the parse of a sentence that
    /// the library chooses.
    pub fn resolve_row<'a>(&'a self, run: &mut Run, lib: &str, parse: impl FnMut(&'a str) -> Node) {
        self.trees.row(run, "atis_resolve", lib, |got| self.trees.check_chosen(got), parse);
    }
}

// ------------------------------------------------------------------ C

/// The tokens of a declaration, for the libraries that read tokens: c.json's
/// patterns and strings, longest strings first, as one regex of many
/// patterns. At a point, the first of them that matches there gives the
/// token, as in one alternation of them all, and the match names it without
/// capture groups, which would make the search several times slower. A
/// keyword is read as an identifier, then looked up.
pub struct Scanner {
    patterns: regex_automata::meta::Regex,
    /// The terminal of each pattern.
    names: Vec<String>,
    words: std::collections::HashMap<String, String>,
}

impl Scanner {
    /// The terminal of the token or blanks at byte `at` of `text` ("BLANK"
    /// for blanks), and where it ends.
    pub fn token_at<'s>(&'s self, text: &str, at: usize) -> (&'s str, usize) {
        let input = regex_automata::Input::new(text).range(at..).anchored(regex_automata::Anchored::Yes);
        let m = self.patterns.find(input).unwrap_or_else(|| panic!("no token at {:?}", &text[at..text.len().min(at + 30)]));
        let name = &self.names[m.pattern().as_usize()];
        let name = if name == "IDENTIFIER" { self.words.get(&text[at..m.end()]).unwrap_or(name) } else { name };
        (name, m.end())
    }

    /// (terminal, text) for each token of `text`.
    pub fn tokens<'t>(&'t self, text: &'t str) -> Vec<(&'t str, &'t str)> {
        let mut out = Vec::new();
        let mut at = 0;
        while at < text.len() {
            let (name, end) = self.token_at(text, at);
            if name != "BLANK" {
                out.push((name, &text[at..end]));
            }
            at = end;
        }
        out
    }
}

/// The C workload, on the grammar and declarations that tools/c.py writes
/// to inputs/c/: C read with no symbol table, so a typedef name is an
/// identifier. `c` returns the one parse of each top-level declaration that
/// the library chooses.
pub struct CWorkload {
    pub trees: TreeWorkload,
    /// c.json's terminals: name -> ("string" or "pattern", text).
    pub terminals: Vec<(String, String, String)>,
    blank: String,
}

impl CWorkload {
    pub fn load() -> CWorkload {
        let (trees, d) = TreeWorkload::load("c");
        let terminals = d["terminals"].as_object().unwrap().iter().map(|(n, v)| (n.clone(), string(&v[0]), string(&v[1]))).collect();
        CWorkload { trees, terminals, blank: string(&d["blank"]) }
    }

    pub fn scanner(&self) -> Scanner {
        let escape = |s: &str| regex::escape(s);
        let words: std::collections::HashMap<String, String> = self
            .terminals
            .iter()
            .filter(|(_, kind, text)| kind == "string" && text.chars().all(|c| c.is_ascii_alphanumeric() || c == '_'))
            .map(|(n, _, text)| (text.clone(), n.clone()))
            .collect();
        let mut others: Vec<&(String, String, String)> =
            self.terminals.iter().filter(|(_, kind, text)| kind == "string" && !words.contains_key(text)).collect();
        others.sort_by_key(|(_, _, text)| std::cmp::Reverse(text.len()));
        let mut names = vec!["BLANK".to_owned()];
        let mut patterns = vec![self.blank.clone()];
        for n in ["STRING_LITERAL", "F_CONSTANT", "I_CONSTANT", "IDENTIFIER"] {
            let (_, _, pattern) = self.terminals.iter().find(|(name, _, _)| name == n).unwrap();
            patterns.push(pattern.clone());
            names.push(n.to_owned());
        }
        for (n, _, text) in others {
            patterns.push(escape(text));
            names.push(n.clone());
        }
        Scanner { patterns: regex_automata::meta::Regex::new_many(&patterns).unwrap(), names, words }
    }

    /// The `c` row: `parse` returns the parse of a declaration that the
    /// library chooses.
    pub fn resolve_row<'a>(&'a self, run: &mut Run, lib: &str, parse: impl FnMut(&'a str) -> Node) {
        self.trees.row(run, "c", lib, |got| self.trees.check_chosen(got), parse);
    }
}

#[cfg(test)]
mod tests {
    use super::{check_resolve, edge_case_value, json_str, AmbigWorkload, AtisWorkload, Expr, Json, Node, TreeWorkload, EDGE_CASE_INPUT, SURROGATE_CASES};

    /// s -> e SEMI, e -> IDENTIFIER | CONSTANT | e STAR e, on one text.
    fn small_workload(text: &str, tokens: &[(&str, &str)]) -> TreeWorkload {
        let rule_list: Vec<(String, Vec<String>)> = [("e", vec!["CONSTANT"]), ("e", vec!["IDENTIFIER"]), ("e", vec!["e", "STAR", "e"]), ("s", vec!["e", "SEMI"])]
            .map(|(l, r)| (l.to_owned(), r.into_iter().map(str::to_owned).collect()))
            .into();
        TreeWorkload {
            grammar: String::new(),
            bnf: String::new(),
            texts: vec![(text.into(), tokens.iter().map(|&(k, t)| (k.to_owned(), t.to_owned())).collect())],
            start: "s".into(),
            rules: rule_list.iter().cloned().collect(),
            rule_list,
        }
    }

    fn id(x: &str) -> Node {
        Node::new("e", vec![Node::token("IDENTIFIER", x)])
    }

    fn times(left: Node, right: Node) -> Node {
        Node::new("e", vec![left, Node::token("STAR", "*"), right])
    }

    fn statement(e: Node) -> Node {
        Node::new("s", vec![e, Node::token("SEMI", ";")])
    }

    #[test]
    fn the_tree_checks_refuse_a_wrong_result() {
        let w = small_workload("a * b;", &[("IDENTIFIER", "a"), ("STAR", "*"), ("IDENTIFIER", "b"), ("SEMI", ";")]);
        assert!(w.check_chosen(&[statement(times(id("a"), id("b")))]).is_ok());
        assert!(w.check_chosen(&[statement(times(id("b"), id("a")))]).is_err(), "another text's tokens");
        let flat = Node::new("s", vec![id("a"), Node::token("STAR", "*"), id("b"), Node::token("SEMI", ";")]);
        assert!(w.check_chosen(&[flat]).is_err(), "a node that is no rule");
        assert!(w.check_chosen(&[statement(times(Node::token("e", "a"), id("b")))]).is_err(), "a rule's name as a terminal");
        let constant = Node::new("e", vec![Node::token("CONSTANT", "a")]);
        assert!(w.check_chosen(&[statement(times(constant, id("b")))]).is_err(), "a token as another terminal");
        assert!(w.check_chosen(&[]).is_err(), "no result");
        let w = TreeWorkload { start: "e".into(), ..w };
        assert!(w.check_chosen(&[statement(times(id("a"), id("b")))]).is_err(), "a root that is not the start symbol");
    }

    #[test]
    fn the_every_parse_check_refuses_a_wrong_result() {
        let star = ("STAR", "*");
        let trees = small_workload("a * b * c;", &[("IDENTIFIER", "a"), star, ("IDENTIFIER", "b"), star, ("IDENTIFIER", "c"), ("SEMI", ";")]);
        let mut w = AtisWorkload { trees, parses: vec![2], category: Default::default() };
        let left = statement(times(times(id("a"), id("b")), id("c")));
        let right = statement(times(id("a"), times(id("b"), id("c"))));
        assert!(w.check_every(&[vec![left.clone(), right.clone()]]).is_ok());
        assert!(w.check_every(&[vec![right.clone(), left.clone()]]).is_ok(), "any order");
        assert!(w.check_every(&[vec![left.clone()]]).is_err(), "a missing parse");
        assert!(w.check_every(&[vec![left.clone(), left.clone()]]).is_err(), "one parse twice");
        let wrong = statement(times(id("a"), times(id("c"), id("b"))));
        assert!(w.check_every(&[vec![left.clone(), wrong]]).is_err(), "one of another text's parses");
        assert!(w.check_every(&[]).is_err(), "no result");
        w.parses = vec![1];
        assert!(w.check_every(&[vec![left, right]]).is_err(), "a parse too many");
    }

    #[test]
    fn the_ambiguous_checks_refuse_a_wrong_result() {
        let w = AmbigWorkload::load();
        assert!(w.check_every(&w.values).is_ok());
        let mut wrong = w.values.clone();
        wrong[3].pop();
        assert!(w.check_every(&wrong).is_err(), "a missing parse");
        assert!(w.check_every(&w.values[1..]).is_err(), "a missing line");

        let num = Expr::Num;
        let parse = Expr::op('+', num(1), Expr::op('*', num(2), num(3)));
        assert!(check_resolve(&["1 + 2 * 3"], &[parse.clone()]).is_ok());
        assert!(check_resolve(&["1 * 2 + 3"], &[parse.clone()]).is_err(), "another line's operators");
        assert!(check_resolve(&["1 + 2 * 4"], &[parse]).is_err(), "another line's numbers");
        assert!(check_resolve(&["1 + 2 * 3"], &[]).is_err(), "no result");
    }

    #[test]
    fn serde_json_reads_the_edge_cases() {
        let v: Json = serde_json::from_str(EDGE_CASE_INPUT).unwrap();
        assert!(v == edge_case_value(), "{v:?}");
    }

    #[test]
    fn serde_json_keeps_duplicate_keys_in_order() {
        let v: Json = serde_json::from_str(r#"{"a": 1, "b": 2, "a": 3}"#).unwrap();
        let num = |k: &str, n| (k.to_owned(), Json::Num(n));
        assert!(v == Json::Obj(vec![num("a", 1.0), num("b", 2.0), num("a", 3.0)]), "{v:?}");
    }

    #[test]
    fn json_strings_decode_surrogate_pairs() {
        for (quoted, want) in SURROGATE_CASES {
            assert_eq!(json_str(quoted), want, "json_str {quoted}");
        }
    }
}
