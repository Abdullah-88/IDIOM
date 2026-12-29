#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ "$#" -ne 1 ]; then echo "usage: $0 NEW_OUTPUT_DIRECTORY" >&2; exit 2; fi
out=$(realpath -m "$1")
mkdir "$out"
python - <<'PY'
from idiom.__main__ import ROOT, select
for cc in ('gcc','clang'): select(ROOT/'build/native',cc)
PY
for lane in gcc clang; do
    name=idiom; [ "$lane" = gcc ] || name=idiom-clang
    exe="build/native/$name"; parent="build/cells-parent/$name"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --workers 2 --output "$out/history-$lane.json"
    python -m idiom.operation_ownership_screen --compiler "$exe" --history "$out/history-$lane.json" --output "$out/operation-$lane.json" --require-complete --require-native-states
    python -m idiom.ownership_report_parity --compiler "$exe" --parent "$parent" --history "$out/history-$lane.json" --output "$out/report-parity-$lane.json"
    python -m idiom.ownership_identity_screen --compiler "$exe" --parent "$parent" --output "$out/identity-$lane.json"
done
