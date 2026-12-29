#!/bin/sh
# Reproduce N2 native ownership path regression; Python is test-only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-n2.sh CANDIDATE N1_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"
cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
python tests/e6_native_closure/check.py --compiler "$candidate" --parent "$parent" --output "$output/n1-focused.json"
python tests/e6_n2/check.py --compiler "$candidate" --parent "$parent" --output "$output/n2-focused.json"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
python tests/e6_n2/replay.py --compiler "$candidate" --parent "$parent" --history "$output/historical.json" --output "$output/replay.json"
