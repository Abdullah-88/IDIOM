#!/bin/sh
# Test-only Python orchestration. All compilation is performed by native IDIOM.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: tools/test-e1-e7.sh NATIVE_COMPILER N3_PARENT NEW_OUTPUT_DIR' >&2; exit 2; }
compiler=$(realpath -- "$1"); parent=$(realpath -- "$2"); out=$(realpath -m -- "$3")
mkdir "$out"; cd "$root"; export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
python tests/e1_e7/check.py --compiler "$compiler" --output "$out/focused.json"
python tests/e1_e7/editor.py --compiler "$compiler" --output "$out/editor.json"
python tests/e6_n3/check.py --compiler "$compiler" --output "$out/n3.json"
python -m idiom.e6b_completion_screen --compiler "$compiler" --parent "$parent" --historical --gate --output "$out/historical.json"
