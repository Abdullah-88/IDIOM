#!/bin/sh
# Replay the production SCC extraction and comparison; no Python compiler fallback.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 4 ] || { echo 'Usage: tools/test-e2-recursive-r3.sh R2_PARENT R3_GCC R3_CLANG NEW_OUTPUT_DIR' >&2; exit 2; }
parent=$(realpath "$1"); gcc_native=$(realpath "$2"); clang_native=$(realpath "$3"); out=$(realpath -m "$4")
mkdir "$out"; cd "$root"
python tests/e2_recursive_r3/extract_slice.py "$out/graph_slice.idiom"
"$parent" emit "$out/graph_slice.idiom" "$out/graph_slice.c"
for lane in gcc clang sanitized-clang; do
    case $lane in gcc) cc=gcc; set -- -O2;; clang) cc=clang; set -- -O2;; sanitized-clang) cc=clang; set -- -O1 -fsanitize=address,undefined -fno-omit-frame-pointer;; esac
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "$@" -I bootstrap/user_runtime "-DGRAPH_GENERATED_C=\"$out/graph_slice.c\"" tests/e2_recursive_r3/graph_controls.c -o "$out/graph-$lane"
    ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$out/graph-$lane" > "$out/graph-$lane.log"
    cat "$out/graph-$lane.log"
done
for lane in gcc clang; do
    case $lane in gcc) exe=$gcc_native;; clang) exe=$clang_native;; esac
    python tests/e2_recursive_r3/production_matrix.py "$parent" "$exe" "$out/matrix-$lane.json"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --output "$out/parity-$lane.json"
    python -m idiom.e2_recursive_r2_screen "$exe" "$out/r2-$lane.json"
    python -m idiom.e2_recursive_native_screen "$exe" "$out/r1-$lane.json"
    python -m idiom.e2_optional_screen "$exe" "$out/optional-$lane.json"
done
