#!/bin/sh
# Fail closed if either native toolchain or a required check is absent.
set -eu
cd "$(dirname "$0")/.."
[ "$#" = 1 ] || { echo "usage: tools/qualify-r65.sh NEW_DIRECTORY" >&2; exit 2; }
for cc in gcc clang; do
    command -v "$cc" >/dev/null || { echo "missing compiler: $cc" >&2; exit 3; }
done
mkdir -- "$1"
out=$(realpath "$1")
export PYTHONDONTWRITEBYTECODE=1
export IDIOM_RUNTIME_DIR="$PWD/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$PWD/stdlib"
python3 tests/r64/grammar.py
for cc in gcc clang; do
    export IDIOM_CC="$cc" IDIOM_BOOTSTRAP_OPT=-O0
    tools/bootstrap-native.sh "$out/$cc"
    compiler="$out/$cc/compiler3"
    python3 tests/r62/check.py "$compiler"
    python3 tests/r63/check.py "$compiler"
    python3 tests/r64/check.py "$compiler"
    python3 tests/r65/check.py "$compiler"
    tests/r65/extra.sh "$compiler"
    python3 tests/r64/reset_matrix.py "$compiler" "$out/$cc-resets.json"
    (cd "$out/$cc" && sha256sum -c SHA256SUMS)
    python3 tests/r61/check.py "$compiler" "$out/$cc-focused"
    python3 tests/r61/ir_replay.py "$out/$cc-focused" "$out/$cc-ir.json"
    python3 tests/r61/matrices.py "$compiler" "$out/$cc-matrices.json"
    python3 tests/r60/check.py "$compiler" "$out/$cc-previous"
    python3 tests/r60/generic_graphs.py "$compiler" "$out/$cc-graphs.json"
    python3 tools/benchmark-r61.py "$compiler" "$out/$cc-bench.json"
done
for n in 1 2 3 4; do
    cmp "$out/gcc/generation$n.c" "$out/clang/generation$n.c"
done
unset IDIOM_CC
bash tests/r65/regress.sh "$out/gcc/compiler3" "$out/gcc-regression"
echo 'Dual bootstrap and selected regression suites passed.'
