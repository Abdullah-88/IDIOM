#!/bin/sh
# Actual native compiler regression; the Python scripts are independent test orchestration only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: tools/test-e2-recursive-r4b.sh NEW_OUTPUT_DIR' >&2; exit 2; }
out=$(realpath -m "$1"); mkdir "$out"; cd "$root"
parent="$root/build/r4a_verified/idiom"
for lane in gcc clang; do
    case $lane in gcc) exe="$root/build/native/idiom";; clang) exe="$root/build/native/idiom-clang";; esac
    python -m idiom.e2_recursive_r4b_screen "$exe" "$parent" "$out/final-focused-$lane.json"
    python tests/e2_recursive_r4b/graph_matrix.py "$exe" "$out/matrix-$lane.json"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --output "$out/parity-$lane.json"
    for suite in e2_recursive_native e2_recursive_r2 e2_optional; do
        # Raw old expectation differences are required, then checked against exact names.
        status=0; python -m "idiom.${suite}_screen" "$exe" "$out/$suite-$lane.json" || status=$?
        [ "$status" -eq 1 ] || { echo "Unexpected inherited suite exit: $suite $status" >&2; exit 1; }
    done
    mkdir "$out/inherited-$lane"
    for suite in e1 e1b e2 e3 e3b e3c e3d e3d_separate e4a e4b e4c e4d e5b e5d e5e e6a e6b; do
        python -m "idiom.${suite}_screen" --compiler "$exe" --output "$out/inherited-$lane/$suite.json"
    done
    python -m idiom.protocol_screen --build build/native --compiler "$lane" --output "$out/protocol-$lane.json"
done
python tests/e2_recursive_r4b/compatibility_check.py "$out"
python -m idiom.diagnostic_screen --build build/native --output "$out/diagnostics.json"
python -m idiom.language_screen --compiler build/native/idiom-clang --output "$out/language.json"
