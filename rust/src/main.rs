//! Rust: Hyperlark against pest, nom, chumsky, tree-sitter and lalrpop, and
//! Hyperlark's Earley against bnf, santiago, rustemo and tree-sitter on an
//! ambiguous grammar, against bnf, santiago and rustemo on C read with no
//! symbol table, and against bnf and santiago on ATIS, an English grammar
//! of 4,592 rules.
//!
//! Writes results/rust.json (or the path given). Each library is timed in a
//! binary of its own (src/bin/<library>/), which this one runs in turn: the
//! harness is built with LTO as one unit per binary, and with every library
//! in one binary, adding Hyperlark's source to it doubled pest's time. Every
//! library's output is checked before it is timed: on JSON every library must
//! build the same `Json` value as serde_json, whose digest must match
//! inputs/expected.json; on calc every answer must match it; on the
//! ambiguous lines the sorted values of every parse must match it, and a
//! chosen parse must be one of its line's parses; on C and
//! ATIS a parse must be one of its text's parses under the grammar. A library
//! that disagrees is not timed, and the run exits non-zero. A source build
//! (feature `source`, run.sh's rust-source leg) times only Hyperlark, and adds
//! rows that call hyperlark-core directly (`hyperlark-core-*`).
//!
//!     python3 ../tools/c.py && python3 ../tools/atis.py  # once: the C and ATIS files
//!     cargo build --release --bins && cargo run --release -- [out.json]

use std::path::PathBuf;
use std::process::{Command, Stdio};

/// The binaries under src/bin/, in the order they run.
const LIBRARIES: &[&str] = &["hyperlark", "pest", "nom", "chumsky", "tree-sitter", "lalrpop", "bnf", "rustemo", "santiago"];

/// Each package in Cargo.lock: name, version, its `source` line if any (a
/// path dependency has none), and its dependencies as the lock names them:
/// by name, or by name and version when the lock holds two versions of it.
fn locked_packages(lock: &str) -> Vec<(String, String, Option<String>, Vec<String>)> {
    let mut out = Vec::new();
    for entry in lock.split("[[package]]").skip(1) {
        let field = |key: &str| {
            entry.lines().find_map(|l| l.strip_prefix(key)).map(|v| v.trim().trim_matches('"').to_owned())
        };
        let dependencies = entry.split_once("dependencies = [").map_or(Vec::new(), |(_, list)| {
            list.lines().take_while(|l| *l != "]").filter_map(|l| Some(l.trim().strip_prefix('"')?.strip_suffix("\",")?.to_owned())).collect()
        });
        if let (Some(name), Some(version)) = (field("name = "), field("version = ")) {
            out.push((name, version, field("source = "), dependencies));
        }
    }
    out
}

fn main() {
    let root = harness::root();
    let lock = harness::read(&root.join("rust/Cargo.lock"));
    // Cargo skips a patch whose version doesn't match Cargo.toml and builds
    // the registry's crate instead; the results would name the wrong one.
    if let Some((_, unused)) = lock.split_once("[[patch.unused]]") {
        eprintln!("a patched crate was not used (its version doesn't match Cargo.toml):\n{}", unused.trim());
        std::process::exit(2);
    }
    let source = cfg!(feature = "source");
    // A source build times no other library: their binaries are built from
    // the same code in both builds, and the prebuilt one times them.
    let libraries = if source { &["hyperlark"][..] } else { LIBRARIES };
    // The Hyperlark crates this build linked, and where Cargo.lock says each
    // came from. A path dependency has no `source`; run.sh names its directory.
    let mut ours = vec!["hyperlark".to_owned(), "hyperlark-types".to_owned()];
    if source {
        ours.push("hyperlark-core".to_owned());
    } else {
        // The crate links the prebuilt crate of the target it's built for,
        // and this names the Linux glibc one, so another target would
        // record a crate that the build didn't link.
        if !cfg!(all(target_os = "linux", target_env = "gnu")) {
            eprintln!("the rust leg runs only on Linux with glibc (see the README's requirements)");
            std::process::exit(2);
        }
        ours.push(format!("hyperlark-prebuilt-{}-linux-gnu", std::env::consts::ARCH));
    }
    let others: &[&str] =
        if source { &[] } else { &["pest", "nom", "chumsky", "logos", "tree-sitter", "tree-sitter-json", "tree-sitter-language", "lalrpop", "lalrpop-util", "bnf", "rustemo", "santiago"] };
    let packages = locked_packages(&lock);
    let hyperlark: Vec<_> = packages
        .iter()
        .filter(|(name, ..)| ours.contains(name))
        .map(|(name, version, source, _)| {
            let from = match source.as_deref() {
                Some("registry+https://github.com/rust-lang/crates.io-index") => "crates.io".to_owned(),
                Some(other) => other.to_owned(),
                None => std::env::var("HYPERLARK_FROM").unwrap_or_else(|_| "path".into()),
            };
            serde_json::json!({ "name": name, "version": version, "from": from })
        })
        .collect();
    // Each library at the version the harness depends on, which the lock
    // names with the version when it holds two (bnf brings a nom 8 beside
    // the harness's nom 7).
    let direct = &packages.iter().find(|(name, ..)| name == env!("CARGO_PKG_NAME")).expect("the harness in Cargo.lock").3;
    let matched: Vec<_> = packages
        .iter()
        .filter(|(name, version, ..)| {
            others.contains(&name.as_str()) && (direct.contains(name) || direct.contains(&format!("{name} {version}")))
        })
        .collect();
    if others.iter().any(|other| matched.iter().filter(|(name, ..)| name == other).count() != 1) {
        eprintln!("Cargo.lock doesn't give one version for each of {others:?}: the harness depends on {direct:?}");
        std::process::exit(2);
    }
    let versions: serde_json::Map<_, _> =
        matched.iter().map(|(name, version, ..)| (name.clone(), version.clone().into())).collect();
    let bins = std::env::current_exe().unwrap().parent().unwrap().to_path_buf();
    let mut rows = Vec::new();
    let mut failed = Vec::new();
    for lib in libraries {
        let out = Command::new(bins.join(lib)).stderr(Stdio::inherit()).output();
        match out {
            Ok(out) if out.status.success() => match serde_json::from_slice::<harness::ChildOutput>(&out.stdout) {
                Ok((got_rows, got_failed)) => {
                    rows.extend(got_rows);
                    failed.extend(got_failed);
                }
                Err(e) => failed.push(format!("{lib}: its binary printed something other than its rows ({e})")),
            },
            Ok(out) => failed.push(format!("{lib}: its binary exited with {}", out.status)),
            Err(e) => failed.push(format!("{lib}: its binary did not run ({e}); build it with `cargo build --release --bins`")),
        }
    }

    let rustc = env!("HARNESS_RUSTC_VERSION");
    let dirty = std::env::var("HARNESS_DIRTY").ok();
    let out = serde_json::json!({
        "schema": 1,
        // run.sh records the harness's commit once, for every leg.
        "harness_commit": std::env::var("HARNESS_COMMIT").ok(),
        "harness_dirty": match dirty.as_deref() { Some("true") => Some(true), Some("false") => Some(false), _ => None },
        "hyperlark": hyperlark,
        "versions": versions,
        "runtime": rustc,
        "method": {
            "warmup": harness::WARMUP, "runs": harness::RUNS,
            "slow_workloads": harness::SLOW_WORKLOADS, "slow_warmup": harness::SLOW_WARMUP, "slow_runs": harness::SLOW_RUNS,
        },
        "failed": failed,
        "rows": rows,
    });
    let dest = std::env::args().nth(1).map(PathBuf::from).unwrap_or_else(|| root.join("results/rust.json"));
    std::fs::create_dir_all(dest.parent().unwrap()).unwrap();
    std::fs::write(&dest, serde_json::to_string_pretty(&out).unwrap() + "\n").unwrap();
    println!("wrote {}", dest.display());
    if !failed.is_empty() {
        eprintln!("FAILED:\n  {}", failed.join("\n  "));
        std::process::exit(1);
    }
}
