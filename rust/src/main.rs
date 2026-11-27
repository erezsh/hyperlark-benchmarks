//! Rust: Hyperlark against pest, nom, chumsky, tree-sitter and lalrpop.
//!
//! Writes results/rust.json (or the path given). Every library's output is
//! checked before it is timed: on JSON every library must build the same
//! `Json` value, whose digest must match inputs/expected.json; on calc every
//! answer must match it. A library that disagrees is not timed, and the run
//! exits non-zero. A source build (feature `source`, run.sh's rust-source
//! leg) times only Hyperlark, and adds rows that call hyperlark-core
//! directly (`hyperlark-core-*`).
//!
//!     cargo run --release -- [out.json]

use std::path::{Path, PathBuf};
use std::time::Instant;

use hyperlark::{Lark, LarkOptions, ParserKind};

mod calc_libs;
mod json_libs;

fn hyperlark(grammar: &str, parser: ParserKind) -> Lark {
    let options = LarkOptions {
        parser: Some(parser),
        maybe_placeholders: Some(false),
        ..LarkOptions::default()
    };
    Lark::from_lark_source(grammar, options).expect("build the Hyperlark parser")
}

// ---------------------------------------------------------------- the harness
const WARMUP: usize = 10;
const RUNS: usize = 50;

/// The wall time in seconds of each of RUNS calls after WARMUP.
fn timed(mut f: impl FnMut()) -> Vec<f64> {
    for _ in 0..WARMUP {
        f();
    }
    (0..RUNS)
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
fn same(a: f64, b: f64) -> bool {
    a.to_bits() == b.to_bits() || (a.is_nan() && b.is_nan())
}

struct Run {
    rows: Vec<serde_json::Value>,
    failed: Vec<String>,
}

impl Run {
    fn row(&mut self, workload: &str, lib: &str, bytes: usize, targets: usize, ok: Result<(), String>, f: impl FnMut()) {
        // Linking Hyperlark from source moves the other libraries' code, and
        // their times move with it (pest's doubled), so a source build times
        // only Hyperlark's rows.
        if hyperlark::IS_SOURCE_BUILD && !lib.starts_with("hyperlark") {
            println!("{workload:5} {lib:22} not timed in a source build");
            return;
        }
        if let Err(why) = ok {
            println!("{workload:5} {lib:22} WRONG RESULT, not timed");
            self.failed.push(format!("{workload}/{lib}: {why}"));
            return;
        }
        let samples = timed(f);
        let mut sorted = samples.clone();
        sorted.sort_by(f64::total_cmp);
        println!("{workload:5} {lib:22} {:9.3} ms", sorted[0] * 1e3);
        self.rows.push(serde_json::json!({
            "workload": workload, "lib": lib, "metric": "parse", "bytes": bytes, "targets": targets,
            "best_s": sorted[0], "median_s": median(&sorted), "samples_s": samples,
        }));
    }
}

fn read(path: &Path) -> String {
    std::fs::read_to_string(path).unwrap_or_else(|e| panic!("read {}: {e}", path.display()))
}

/// Each package in Cargo.lock: name, version, and its `source` line if any
/// (a path dependency has none).
fn locked_packages(lock: &str) -> Vec<(String, String, Option<String>)> {
    let mut out = Vec::new();
    for entry in lock.split("[[package]]").skip(1) {
        let field = |key: &str| {
            entry.lines().find_map(|l| l.strip_prefix(key)).map(|v| v.trim().trim_matches('"').to_owned())
        };
        if let (Some(name), Some(version)) = (field("name = "), field("version = ")) {
            out.push((name, version, field("source = ")));
        }
    }
    out
}

fn main() {
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap().to_path_buf();
    let inputs = root.join("inputs");
    let lock = read(&root.join("rust/Cargo.lock"));
    // Cargo skips a patch whose version doesn't match Cargo.toml and builds
    // the registry's crate instead; the results would name the wrong one.
    if let Some((_, unused)) = lock.split_once("[[patch.unused]]") {
        eprintln!("a patched crate was not used (its version doesn't match Cargo.toml):\n{}", unused.trim());
        std::process::exit(2);
    }
    let expected: serde_json::Value = serde_json::from_str(&read(&inputs.join("expected.json"))).unwrap();
    let mut run = Run { rows: Vec::new(), failed: Vec::new() };

    json_libs::rows(&mut run, &inputs, &expected);
    calc_libs::rows(&mut run, &inputs, &expected);

    let rustc = env!("HARNESS_RUSTC_VERSION");
    // The Hyperlark crates this build linked, and where Cargo.lock says each
    // came from. A path dependency has no `source`; run.sh names its directory.
    let mut ours = vec!["hyperlark".to_owned(), "hyperlark-types".to_owned()];
    if hyperlark::IS_SOURCE_BUILD {
        ours.push("hyperlark-core".to_owned());
    } else {
        ours.push(format!("hyperlark-prebuilt-{}-linux-gnu", std::env::consts::ARCH));
    }
    // A source build times no other library.
    let others: &[&str] = if hyperlark::IS_SOURCE_BUILD {
        &[]
    } else {
        &["pest", "nom", "chumsky", "logos", "tree-sitter", "tree-sitter-json", "lalrpop", "lalrpop-util"]
    };
    let packages = locked_packages(&lock);
    let hyperlark: Vec<_> = packages
        .iter()
        .filter(|(name, ..)| ours.contains(name))
        .map(|(name, version, source)| {
            let from = match source.as_deref() {
                Some("registry+https://github.com/rust-lang/crates.io-index") => "crates.io".to_owned(),
                Some(other) => other.to_owned(),
                None => std::env::var("HYPERLARK_FROM").unwrap_or_else(|_| "path".into()),
            };
            serde_json::json!({ "name": name, "version": version, "from": from })
        })
        .collect();
    let versions: serde_json::Map<_, _> = packages
        .iter()
        .filter(|(name, ..)| others.contains(&name.as_str()))
        .map(|(name, version, _)| (name.clone(), version.clone().into()))
        .collect();
    let dirty = std::env::var("HARNESS_DIRTY").ok();
    let out = serde_json::json!({
        "schema": 1,
        // run.sh records the harness's commit once, for every leg.
        "harness_commit": std::env::var("HARNESS_COMMIT").ok(),
        "harness_dirty": match dirty.as_deref() { Some("true") => Some(true), Some("false") => Some(false), _ => None },
        "hyperlark": hyperlark,
        "versions": versions,
        "runtime": rustc,
        "method": { "warmup": WARMUP, "runs": RUNS },
        "failed": run.failed,
        "rows": run.rows,
    });
    let dest = std::env::args().nth(1).map(PathBuf::from).unwrap_or_else(|| root.join("results/rust.json"));
    std::fs::create_dir_all(dest.parent().unwrap()).unwrap();
    std::fs::write(&dest, serde_json::to_string_pretty(&out).unwrap() + "\n").unwrap();
    println!("wrote {}", dest.display());
    if !run.failed.is_empty() {
        eprintln!("FAILED:\n  {}", run.failed.join("\n  "));
        std::process::exit(1);
    }
}
