fn main() {
    lalrpop::process_src().expect("lalrpop codegen");
    // The compiler that builds the harness, which its results name.
    let rustc = std::env::var("RUSTC").unwrap_or_else(|_| "rustc".into());
    let out = std::process::Command::new(rustc).arg("--version").output().expect("rustc --version");
    println!("cargo:rustc-env=HARNESS_RUSTC_VERSION={}", String::from_utf8_lossy(&out.stdout).trim());
}
