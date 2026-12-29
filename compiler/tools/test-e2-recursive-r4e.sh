#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: tools/test-e2-recursive-r4e.sh NEW_OUTPUT_DIR' >&2; exit 2; }
out=$(realpath -m "$1"); mkdir "$out"; cd "$root"
for lane in gcc clang; do
    exe="$root/build/native/idiom"; [ "$lane" = gcc ] || exe="$exe-clang"
    python tests/e2_recursive_r4e/screen.py "$exe" "$root/build/r4d_verified/idiom" "$out/focused-$lane.json"
    python tests/e2_recursive_r4e/interop.py "$exe" "$out/interop-$lane.json"
    if python -m idiom.e2_recursive_r4d_screen "$exe" "$root/build/r4c_verified/idiom" "$out/r4d-$lane.json"; then
        echo 'Expected historical raw rejection change did not occur' >&2; exit 1
    fi
    python tests/e2_recursive_r4e/compatibility.py "$exe" "$root/build/r4d_verified/idiom" "$out/r4d-$lane.json" "$out/compat-$lane.json"
    python -m idiom.e2_recursive_r4c_screen "$exe" "$root/build/r4b_verified/idiom" "$out/r4c-$lane.json"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$root/build/r4d_verified/idiom" --historical --gate --workers 2 --output "$out/parity-$lane.json"
    python -m idiom.protocol_screen --build build/native --compiler "$lane" --output "$out/protocol-$lane.json"
done
python -m idiom.diagnostic_screen --build build/native --output "$out/diagnostics.json"
