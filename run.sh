#!/usr/bin/env bash
# Runs the benchmarks and writes results/*.json and results/REPORT.md.
#
#   ./run.sh                 # every leg
#   ./run.sh python rust     # some of them
#
# The legs are python, js, rust and rust-source.
#
# Needs uv (Python), Node 22 or later (JS) and rustup (Rust). Each leg installs
# exactly what its lock file names: python/uv.lock, js/package-lock.json,
# rust/Cargo.lock.
#
# To time a Hyperlark other than the published release:
#   RESULTS=<dir>             write results there instead of results/
#   HYPERLARK_WHEEL=<file>    Python: install this wheel in place of the locked release
#   HYPERLARK_JS=<dir>        JS: import this package directory in place of the locked release
#   HYPERLARK_CRATES=<dir>    Rust: unpacked crate packages, used in place of crates.io
#
# The rust-source leg needs a Hyperlark Source checkout (licensed):
#   HYPERLARK_SOURCE=<dir>    the checkout, built with the crate's feature `source`
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd -P)

# One leg, in a process of its own so that `set -e` holds inside it:
#   run.sh --leg <name> <results dir>
if [ "${1-}" = --leg ]; then
    leg=$2 results=$3
    case $leg in
    python)
        # Reinstalling Hyperlark replaces any other build left in the venv with
        # the locked release (or the wheel named), so `from` reports what ran.
        env=$here/python/.venv
        [ -z "${HYPERLARK_WHEEL-}" ] || env=$here/python/.venv-wheel
        UV_PROJECT_ENVIRONMENT=$env uv sync --project "$here/python" --frozen --quiet --reinstall-package hyperlark
        [ -z "${HYPERLARK_WHEEL-}" ] ||
            uv pip install --python "$env/bin/python" --quiet --reinstall --no-deps "$HYPERLARK_WHEEL"
        "$env/bin/python" -I "$here/python/bench.py" "$results/python.json"
        ;;
    js)
        (cd "$here/js" && npm ci --no-audit --no-fund --loglevel=error)
        node "$here/js/bench.mjs" "$results/js.json"
        ;;
    rust | rust-source)
        if [ "$leg" = rust-source ]; then
            if [ -z "${HYPERLARK_SOURCE-}" ]; then
                echo "run.sh: the rust-source leg needs HYPERLARK_SOURCE=<a Hyperlark Source checkout>" >&2
                exit 2
            fi
            src=$(cd "$HYPERLARK_SOURCE" && pwd)
        fi
        manifest_dir=$here/rust
        args=(--locked)
        bins=(--bins)
        if [ "$leg" = rust-source ] || [ -n "${HYPERLARK_CRATES-}" ]; then
            # A patched build rewrites Cargo.lock, so it builds from
            # rust/patched/<leg>/rust/, with its own copy of the lock: the
            # committed one is never written, so a killed run leaves nothing to
            # put back. rust/patched/<leg>/ is laid out as this checkout is,
            # because the harness looks for inputs/ and rust/Cargo.lock one
            # level above its manifest's directory.
            patched=$here/rust/patched/$leg
            manifest_dir=$patched/rust
            mkdir -p "$manifest_dir"
            manifest=$(cat "$here/rust/Cargo.toml")
            if [ "$leg" = rust-source ]; then
                # hyperlark-core is on no registry, so only this copy of the
                # manifest names it.
                manifest+=$(printf '\n\n[dependencies.hyperlark-core]\npath = "%s"' "$src/crates/hyperlark-core")
            fi
            # Written only when it changes: a new manifest rebuilds the harness.
            [ "$(cat "$manifest_dir/Cargo.toml" 2>/dev/null)" = "$manifest" ] || printf '%s\n' "$manifest" >"$manifest_dir/Cargo.toml"
            cp -p "$here/rust/rust-toolchain.toml" "$manifest_dir/"
            # Cargo rewrites a fresh copy of the lock, and that rebuilds the
            # harness, so the copy is replaced only when the committed lock's
            # content differs from the one copied last time, or the copy is gone.
            # The record of what was copied is written last.
            if [ ! -e "$manifest_dir/Cargo.lock" ] || ! cmp -s "$here/rust/Cargo.lock" "$patched/Cargo.lock.copied"; then
                cp "$here/rust/Cargo.lock" "$manifest_dir/Cargo.lock"
                cp "$here/rust/Cargo.lock" "$patched/Cargo.lock.copied"
            fi
            ln -sfn "$here/rust/build.rs" "$manifest_dir/build.rs"
            ln -sfn "$here/rust/src" "$manifest_dir/src"
            ln -sfn "$here/inputs" "$patched/inputs"
            export CARGO_TARGET_DIR=$here/rust/target
        fi
        if [ "$leg" = rust-source ]; then
            args=(--features source)
            # It times only Hyperlark, so it builds no other library's binary.
            bins=(--bin hyperlark)
            # A source build needs only these two; the prebuilt crates exist
            # only in the packages.
            for crate in hyperlark hyperlark-types; do
                args+=(--config "patch.crates-io.$crate.path='$src/crates/$crate'")
            done
            # The release the checkout is at, as `git describe` names it:
            # `v0.1.0-beta.4` at the tag, more when past it or changed.
            export CARGO_TARGET_DIR=$here/rust/target-source \
                HYPERLARK_FROM="Hyperlark Source $(git -C "$src" describe --tags --always --dirty)"
        elif [ -n "${HYPERLARK_CRATES-}" ]; then
            crates=$(cd "$HYPERLARK_CRATES" && pwd)
            args=()
            for dir in "$crates"/*/; do
                [ -f "$dir/Cargo.toml" ] || { echo "run.sh: no unpacked crate packages in $crates" >&2; exit 2; }
                crate=$(sed -n 's/^name = "\(.*\)"$/\1/p' "$dir/Cargo.toml" | head -n 1)
                args+=(--config "patch.crates-io.$crate.path='$dir'")
            done
            export HYPERLARK_FROM=$crates
        fi
        # Each library is timed in a binary of its own, which the harness
        # (the default binary) runs in turn, so all of them are built first.
        cd "$manifest_dir" && cargo build --quiet --release "${bins[@]}" "${args[@]}" &&
            cargo run --quiet --release "${args[@]}" -- "$results/$leg.json"
        ;;
    esac
    exit
fi

results=$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "${RESULTS:-$here/results}")
# Results inside this checkout must be in a directory that git ignores, or the
# run's own files would count as a change to the harness.
case $results/ in
"$here"/*)
    if [ "$(git -C "$here" rev-parse --show-toplevel 2>/dev/null)" = "$here" ] && ! git -C "$here" check-ignore -q "$results/"; then
        echo "run.sh: RESULTS=$results is in the harness checkout, and git doesn't ignore it; use a directory under results/ or outside the checkout" >&2
        exit 2
    fi
    ;;
esac
mkdir -p "$results"
legs=("$@")
[ ${#legs[@]} -gt 0 ] || legs=(python js rust rust-source)
for leg in "${legs[@]}"; do
    case $leg in
    python | js | rust | rust-source) ;;
    *) echo "run.sh: no leg named $leg (python, js, rust, rust-source)" >&2; exit 2 ;;
    esac
done

(cd "$here/inputs" && sha256sum -c --quiet SHA256SUMS)
python3 "$here/tools/expected.py" --check
# Neither grammar is carried here: C's has no license, and NLTK's copy of ATIS
# says that its license is "(probably) similar to" CC BY-NC-SA 3.0. Each is
# fetched, checked against a fixed digest, and written in each library's form:
# C's under inputs/c/, with the declarations of inputs/tree_sitter_lexer.i, and
# ATIS's under inputs/atis/, with its test sentences.
python3 "$here/tools/c.py"
python3 "$here/tools/atis.py"
# The harness's commit, and whether its tree has changes: recorded once for
# every leg, and compared again after the legs. Outside a git checkout of
# this repository nothing is recorded.
harness() {
    [ "$(git -C "$here" rev-parse --show-toplevel 2>/dev/null)" = "$here" ] || return 0
    # `set -e` doesn't reach inside $(...), so a failing git stops the run here.
    local head changes
    head=$(git -C "$here" rev-parse HEAD) || return 1
    changes=$(git -C "$here" status --porcelain --untracked-files=normal) || return 1
    echo "$head $([ -z "$changes" ] && echo false || echo true)"
}
unset HARNESS_COMMIT HARNESS_DIRTY
start=$(harness)
if [ -n "$start" ]; then
    export HARNESS_COMMIT=${start% *} HARNESS_DIRTY=${start#* }
fi
# This run's results only: a report never mixes in an earlier run's.
for name in machine python js rust rust-source; do
    rm -f "$results/$name.json"
done
rm -f "$results/REPORT.md"
python3 "$here/tools/machine.py" "$results/machine.json"

# Each leg runs in its own process, so that `set -e` holds inside it, and
# with only the environment it needs: a variable such as RUSTFLAGS or
# NODE_OPTIONS would change the figures with nothing recorded.
keep=(PATH HOME USER LOGNAME LANG LC_ALL TERM TMPDIR CARGO_HOME RUSTUP_HOME
      http_proxy https_proxy no_proxy all_proxy HTTP_PROXY HTTPS_PROXY NO_PROXY ALL_PROXY NODE_USE_ENV_PROXY
      SSL_CERT_FILE SSL_CERT_DIR NODE_EXTRA_CA_CERTS REQUESTS_CA_BUNDLE CURL_CA_BUNDLE
      HARNESS_COMMIT HARNESS_DIRTY HYPERLARK_WHEEL HYPERLARK_JS HYPERLARK_CRATES HYPERLARK_SOURCE)
leg_env=()
for name in "${keep[@]}"; do
    [ -z "${!name+set}" ] || leg_env+=("$name=${!name}")
done

trap 'exit 130' INT TERM
broken=()
changed=
for leg in "${legs[@]}"; do
    [ "$(harness)" = "$start" ] || changed=--harness-changed
    env -i "${leg_env[@]}" "$here/run.sh" --leg "$leg" "$results" || broken+=("$leg")
done
[ "$(harness)" = "$start" ] || changed=--harness-changed
if [ -n "$changed" ]; then
    echo "run.sh: the harness changed during the run" >&2
    broken+=(harness)
fi
python3 "$here/tools/machine.py" --end $changed "$results/machine.json"
python3 "$here/tools/report.py" "$results"
if [ ${#broken[@]} -gt 0 ]; then
    echo "run.sh: these legs failed: ${broken[*]}" >&2
    exit 1
fi
