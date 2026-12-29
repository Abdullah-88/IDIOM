#!/bin/sh
# Native R2 checks and independent graph-oracle checks. No Python compiler fallback.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 2 ] || { echo 'Usage: tools/test-e2-recursive-r2.sh NATIVE_COMPILER NEW_OUTPUT_DIR' >&2; exit 2; }
compiler=$(realpath "$1"); out=$(realpath -m "$2")
mkdir "$out"; cd "$root"
python -m idiom.e2_recursive_r2_screen "$compiler" "$out/r2.json"
python -m idiom.e2_recursive_native_screen "$compiler" "$out/r1.json"
python -m idiom.e2_optional_screen "$compiler" "$out/optional.json"
python -m idiom.e6b_completion_screen --compiler "$compiler" --parent build/r1_verified/idiom --historical --gate --output "$out/parity.json"
PYTHONPATH=. python tests/e2_recursive_r2/graph_oracle.py
for case in main boundary; do
    "$compiler" emit "experiments/e2_layout_graph/$case.idiom" "$out/$case.c"
    for cc in gcc clang; do
        case $cc in gcc) set -- -O2;; clang) set -- -O1 -fsanitize=address,undefined -fno-omit-frame-pointer;; esac
        "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "$@" -I bootstrap/user_runtime "$out/$case.c" -o "$out/$case-$cc"
        ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$out/$case-$cc" > "$out/$case-$cc.out"
    done
    cmp "$out/$case-gcc.out" "$out/$case-clang.out"
done
python -m experiments.e2_layout_graph.compare "$out/main-gcc.out" "$out/graph-gcc.json"
python -m experiments.e2_layout_graph.compare "$out/main-clang.out" "$out/graph-clang.json"
printf 'true\ntrue\n0\nfalse\nfalse\nfalse\ntrue\ntrue\ntrue\ntrue\nfalse\n0\n' > "$out/boundary-expected.out"
cmp "$out/boundary-gcc.out" "$out/boundary-expected.out"
