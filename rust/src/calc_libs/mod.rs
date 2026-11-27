//! The calc workload: one parse per line of calc_large.txt, each to its value,
//! which must match inputs/expected.json.
use std::hint::black_box;
use std::path::Path;

use ::hyperlark::ParserKind;

use crate::{read, Run};

mod hyperlark;
mod lalrpop;
mod nom;

pub fn rows(run: &mut Run, inputs: &Path, expected: &serde_json::Value) {
    // calc: one parse per line, each to its value.
    let text = read(&inputs.join("calc_large.txt"));
    let lines: Vec<&str> = text.lines().filter(|l| !l.trim().is_empty()).collect();
    let answers: Vec<f64> = expected["calc_large.txt"]["answers"]
        .as_array()
        .unwrap()
        .iter()
        .map(|a| a.as_f64().unwrap_or_else(|| a.as_str().unwrap().parse().unwrap()))
        .collect();
    let calc_grammar = read(&inputs.join("grammars/calc.lark"));
    let hc = crate::hyperlark(&calc_grammar, ParserKind::Lalr);
    let hc_earley = crate::hyperlark(&calc_grammar, ParserKind::Earley);
    let lp = lalrpop::builtin::CalcParser::new();
    let lpl = lalrpop::with_logos::CalcParser::new();
    let check = |got: Vec<f64>| -> Result<(), String> {
        let bad = got.iter().zip(&answers).filter(|(g, w)| !crate::same(**g, **w)).count() + got.len().abs_diff(answers.len());
        if bad == 0 { Ok(()) } else { Err(format!("{bad} of {} answers differ from inputs/expected.json", answers.len())) }
    };
    let n: usize = lines.iter().map(|l| l.len()).sum();
    let t = lines.len();
    let ok = check(lines.iter().map(|l| hc.parse_sink(l, None, &mut hyperlark::CalcValue).unwrap().expect("a value, not a hole")).collect());
    run.row("calc", "hyperlark", n, t, ok, || {
        for l in &lines {
            black_box(hc.parse_sink(l, None, &mut hyperlark::CalcValue).unwrap());
        }
    });
    let ok = check(lines.iter().map(|l| hc.parse(l).unwrap().fold(&mut hyperlark::CalcValue)).collect());
    run.row("calc", "hyperlark-tree", n, t, ok, || {
        for l in &lines {
            black_box(hc.parse(l).unwrap().fold(&mut hyperlark::CalcValue));
        }
    });
    let ok = check(lines.iter().map(|l| hc_earley.parse(l).unwrap().fold(&mut hyperlark::CalcValue)).collect());
    run.row("calc", "hyperlark-earley", n, t, ok, || {
        for l in &lines {
            black_box(hc_earley.parse(l).unwrap().fold(&mut hyperlark::CalcValue));
        }
    });
    #[cfg(feature = "source")]
    {
        let core = hyperlark::core::CalcIds::new(&calc_grammar);
        run.row("calc", "hyperlark-core-fold", n, t, check(lines.iter().map(|l| core.parse(l)).collect()), || {
            for l in &lines {
                black_box(core.parse(l));
            }
        });
    }
    run.row("calc", "nom", n, t, check(lines.iter().map(|l| nom::parse(l)).collect()), || {
        for l in &lines {
            black_box(nom::parse(l));
        }
    });
    let ok = check(lines.iter().map(|l| lalrpop::parse_builtin(&lp, l)).collect());
    run.row("calc", "lalrpop-builtin-lexer", n, t, ok, || {
        for l in &lines {
            black_box(lalrpop::parse_builtin(&lp, l));
        }
    });
    let ok = check(lines.iter().map(|l| lalrpop::parse_logos(&lpl, l)).collect());
    run.row("calc", "lalrpop-logos-lexer", n, t, ok, || {
        for l in &lines {
            black_box(lalrpop::parse_logos(&lpl, l));
        }
    });
}
