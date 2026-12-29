#!/bin/sh
# Test-only Python oracle; the compiler and C99 generation remain native.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-n3.sh CANDIDATE N2_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"
cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
python tests/e6_n3/check.py --compiler "$candidate" --output "$output/focused.json" --reports "$output/reports"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
python tests/e6_n3/historical_reports.py --compiler "$candidate" --parent "$parent" --history "$output/historical.json" --output "$output/replay.json"
python tests/e6_native_closure/check.py --compiler "$candidate" --parent "$parent" --output "$output/n1-focused.json"
python tests/e6_n2/check.py --compiler "$candidate" --parent "$parent" --output "$output/n2-focused.json"
python tests/e6_n3/sanitize.py --compiler "$candidate" --output "$output/sanitizers.json"
