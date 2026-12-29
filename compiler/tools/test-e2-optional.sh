#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 2 ] || { echo 'Usage: tools/test-e2-optional.sh NATIVE_COMPILER NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
compiler=$(realpath -- "$1");out=$(realpath -m -- "$2")
[ -x "$compiler" ] && [ ! -e "$out" ] || exit 3
mkdir -p "$out"
cd "$root"
python -m idiom.e2_optional_screen "$compiler" "$out/optional.json" > "$out/optional.log" 2>&1
python -m idiom.e2_json_query_screen --compiler "$compiler" --output "$out/json-query.json" > "$out/json-query.log" 2>&1
./tools/test-e2-recursive-layout.sh > "$out/recursive-layout.log" 2>&1
printf 'Concrete optional, JSON query and experimental recursive-layout screens PASS\n'
