#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ "$#" = 1 ] || { echo "usage: $0 NEW_OUTPUT_DIRECTORY" >&2; exit 2; }
out=$(realpath -m "$1")
mkdir "$out"
python - <<'PY'
from idiom.__main__ import ROOT,select
for cc in ('gcc','clang'): select(ROOT/'build/native',cc)
PY
for lane in gcc clang; do
    n=idiom; [ "$lane" = gcc ] || n=idiom-clang
    exe="build/native/$n"; parent="build/handler-parent/$n"
    python -m idiom.conditional_reset_screen --compiler "$exe" --parent "$parent" --output "$out/conditional-$lane.json"
    python -m idiom.handler_reset_screen --compiler "$exe" --parent "build/evidence-parent/$n" --output "$out/direct-$lane.json"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --workers 2 --output "$out/history-$lane.json"
    python -m idiom.operation_ownership_screen --compiler "$exe" --history "$out/history-$lane.json" --output "$out/operation-$lane.json" --require-complete --require-native-states
done
