#!/bin/sh
# Native compiler verification. The Python scripts are only test drivers/oracles.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 2 ] || { echo 'Usage: tools/test-e2-recursive-native.sh NATIVE_COMPILER NEW_OUTPUT_DIR' >&2; exit 2; }
compiler=$(realpath "$1"); out=$(realpath -m "$2")
mkdir "$out"
cd "$root"
python -m idiom.e2_recursive_native_screen "$compiler" "$out/recursive.json"
# The historical raw screen is expected to return 1 for the one old rejected case.
rc=0
python -m idiom.e6b_completion_screen --compiler "$compiler" --parent build/parent/idiom --historical --gate --output "$out/raw-parity.json" || rc=$?
[ "$rc" -eq 1 ] || { echo "Unexpected raw parity exit $rc" >&2; exit 1; }
python -m idiom.e2_recursive_compat --compiler "$compiler" --parent build/parent/idiom --raw "$out/raw-parity.json" --output "$out/compat.json"
