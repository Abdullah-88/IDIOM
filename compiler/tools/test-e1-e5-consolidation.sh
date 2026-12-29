#!/bin/sh
# Reproduce new E1–E5 tests with the supplied native IDIOM executable.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 2 ] || { echo 'Usage: tools/test-e1-e5-consolidation.sh NATIVE_COMPILER OUTPUT_DIRECTORY' >&2; exit 2; }
compiler=$(realpath -- "$1");out=$(realpath -m -- "$2")
[ -x "$compiler" ] || { echo 'Native compiler is not executable' >&2; exit 2; }
[ ! -e "$out" ] || { echo 'Output directory exists' >&2; exit 3; }
mkdir -p "$out"
cd "$root"
for m in e1_e5_platform e1_e5_closure e1_e5_tree e1_e5_extra e1_e5_integration; do
    python -m "idiom.${m}_screen" --compiler "$compiler" --output "$out/$m.json" > "$out/$m.log" 2>&1
    printf '%s: PASS\n' "$m"
done
./tools/test-e6b-storage.sh > "$out/storage.log" 2>&1
printf 'Experimental stable storage controls: PASS\n'
