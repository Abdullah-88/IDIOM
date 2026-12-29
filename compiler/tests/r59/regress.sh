#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
exe=$(realpath "$1")
out=$(realpath -m "$2")
mkdir -p "$out"
export IDIOM_RUNTIME_DIR=$PWD/bootstrap/user_runtime IDIOM_STDLIB_DIR=$PWD/stdlib PYTHONDONTWRITEBYTECODE=1
run(){ python3 tests/r59/gcc_regression.py "$@"; }
suite(){
  local extra=()
  if [ "$1" = e1 ]; then extra=(--expected-version 'IDIOM 1.0-dev R61-resource-ir-preview'); fi
  run idiom/"$1"_screen.py --compiler "$exe" --output "$out/$1.json" "${extra[@]}"
}
old(){
  run tests/"$1"/check.py "$exe" "$out/$1"
  if [ "$1" = r58_resource_result ]; then run tests/"$1"/fault_check.py "$out/$1/explicit.c" "$out/$1-faults"; elif [ "$1" = r58_channels ]; then run tests/"$1"/fault_check.py "$out/$1" "$out/$1-faults"; fi
}
pids=()
for s in e1 e1b e2 e5e e6a e6b;do suite "$s" >"$out/$s.log" 2>&1 & pids+=($!);done
bad=0
for p in "${pids[@]}";do wait "$p"||bad=1;done
pids=()
for s in r58_channels r58_resource_result r57_multi_regions;do old "$s" >"$out/$s.log" 2>&1 & pids+=($!);done
run tests/e6_resource_flow/check.py "$exe" "$out/flow/report.json" >"$out/flow.log" 2>&1||bad=1
for p in "${pids[@]}";do wait "$p"||bad=1;done
run tests/e1_s/check.py "$exe" "$out/canonical.json" >"$out/canonical.log" 2>&1||bad=1
python3 tests/e1_r32/check.py "$exe" "$out/lexical.json" >"$out/lexical.log" 2>&1||bad=1
python3 tests/r61/grammar.py >"$out/grammar.log" 2>&1||bad=1
exit "$bad"
