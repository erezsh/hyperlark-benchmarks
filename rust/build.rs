fn main() {
    // Once a build script names any file to watch, Cargo reruns it only when
    // a named file changes, so each tool here names the files it reads.
    lalrpop::Configuration::new().emit_rerun_directives(true).set_in_dir("./src").process().expect("lalrpop codegen");
    // rustemo's GLR parsers. The actions files are ours, next to the
    // grammars, so rustemo generates none. rustemo writes each parser under
    // OUT_DIR at the grammar's path relative to the manifest's directory, so
    // the path keeps that directory as its prefix: a patched build's src/ is
    // a symlink, and resolving it would leave the prefix behind.
    let manifest = std::path::PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    // c_parse.rustemo is tools/c.py's: its parser builds rustemo's generic
    // tree, so it needs no actions, and it reads the tokens of the harness's
    // lexer (src/bin/rustemo/main.rs).
    use rustemo_compiler::{BuilderType, LexerType};
    for (grammar, builder, lexer) in [("ambig_value", BuilderType::Default, LexerType::Default),
                                      ("ambig_parse", BuilderType::Default, LexerType::Default),
                                      ("c_parse", BuilderType::Generic, LexerType::Custom)] {
        let path = std::path::Path::new("src/bin/rustemo").join(format!("{grammar}.rustemo"));
        println!("cargo:rerun-if-changed={}", path.display());
        rustemo_compiler::Settings::new()
            .parser_algo(rustemo_compiler::ParserAlgo::GLR)
            .builder_type(builder)
            .lexer_type(lexer)
            .actions(false)
            .process_grammar(&manifest.join(&path))
            .expect("rustemo codegen");
    }
    // tree-sitter's parser for ambig.lark's language (ambig_grammar/grammar.js).
    let ts = std::path::Path::new("src/bin/tree-sitter/ambig_grammar/src");
    println!("cargo:rerun-if-changed={}", ts.display());
    cc::Build::new().include(ts).file(ts.join("parser.c")).warnings(false).compile("tree_sitter_ambig");
    // The compiler that builds the harness, which its results name.
    let rustc = std::env::var("RUSTC").unwrap_or_else(|_| "rustc".into());
    let out = std::process::Command::new(rustc).arg("--version").output().expect("rustc --version");
    println!("cargo:rustc-env=HARNESS_RUSTC_VERSION={}", String::from_utf8_lossy(&out.stdout).trim());
}
