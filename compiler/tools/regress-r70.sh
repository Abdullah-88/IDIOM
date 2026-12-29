#!/bin/sh
set -eu
compiler=$(realpath "$1")
out=$(realpath "$2")
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 IDIOM_RUNTIME_DIR="$PWD/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$PWD/stdlib"
cc=${IDIOM_CC:-gcc}
"$cc" --version
"$compiler" version
tools/assemble-native-source.sh --check
python3 tools/check-canonical-syntax.py
sha256sum -c tests/r70/profile.sha256
for n in 65 64 63 62;do python3 "tests/r$n/check.py" "$compiler";done
sh tests/r65/extra.sh "$compiler"
sh tests/r66/all.sh "$compiler" "$out"
python3 tests/r67/check.py "$compiler"
sh tests/r67/accept.sh
python3 tests/r68/check.py "$compiler"
python3 tests/r68/extended.py "$compiler"
python3 tests/r68/tooling.py "$compiler"
python3 tests/r68/stress.py "$compiler"
python3 tests/r68/matrices.py "$compiler" "$out/$cc-deep.json"
python3 tests/r61/check.py "$compiler" "$out/$cc-focused"
python3 tests/r61/ir_replay.py "$out/$cc-focused" "$out/$cc-ir.json"
python3 tests/r60/check.py "$compiler" "$out/$cc-previous"
python3 tests/r64/reset_matrix.py "$compiler" "$out/$cc-resets.json"
python3 tests/r61/matrices.py "$compiler" "$out/$cc-matrices.json"
python3 tests/r60/generic_graphs.py "$compiler" "$out/$cc-graphs.json"
python3 tools/benchmark-r61.py "$compiler" "$out/$cc-bench.json"
python3 tests/r69/check.py "$compiler"
python3 tests/r69/depth.py "$compiler" "$out/$cc-depth.json"
python3 tests/r69/records_stress.py "$compiler"
python3 tests/powers/check.py "$compiler"
python3 tests/r70/check.py "$compiler"
python3 tests/r70/apps.py "$compiler"
python3 tests/r70/stress.py "$compiler"
echo "PASS complete $cc"
