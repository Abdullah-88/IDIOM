#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
echo '9534d89cdab7793edfd2f72ddb0c2e58610592a668d64116d3a51767623d3ba6  bootstrap/seed' | sha256sum -c -
mkdir "$1"
out=$(realpath "$1")
for cc in gcc clang; do
    export IDIOM_CC="$cc" IDIOM_BOOTSTRAP_OPT=-O0
    tools/bootstrap-native.sh "$out/$cc"
    (cd "$out/$cc" && sha256sum -c SHA256SUMS)
    tools/check-r66.sh "$out/$cc/compiler3" "$out"
done
for file in capacity_transition.c generation1.c generation2.c generation3.c generation4.c profile1.c;do
    cmp "$out/gcc/$file" "$out/clang/$file"
done
unset IDIOM_CC
mkdir "$out/screens"
tools/screens-r66.sh "$out/gcc/compiler3" "$out/screens"
if [ -n "${IDIOM_R65_BASELINE:-}" ];then
    python3 tests/r59/diagnostic_parity.py "$IDIOM_R65_BASELINE" "$out/clang/compiler3" "$out/historical.json"
    python3 tests/r66/parity.py "$IDIOM_R65_BASELINE" "$out/gcc/compiler3" "$out/clang/compiler3" "$out/parity.json"
fi
