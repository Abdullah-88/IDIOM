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
    exe="build/native/$name"; parent="build/storage-parent/$name"
    python -m idiom.exception_cells_screen --compiler "$exe" --parent "$parent" --output "$out/focused-$lane.json"
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --workers 2 --output "$out/history-$lane.json"
    python -m idiom.operation_ownership_screen --compiler "$exe" --history "$out/history-$lane.json" --output "$out/operation-$lane.json"
    python -m idiom.exception_cells_compat --compiler "$exe" --parent "$parent" --output "$out/compat-$lane.json"
done
