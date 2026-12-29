#!/bin/sh
# Replay from the repository root, using explicit candidate and matching parent.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-native-closure.sh CANDIDATE PARAMETER_PARENT NEW_OUTPUT_DIR' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"
cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
python tests/e6_native_closure/check.py --compiler "$candidate" --parent "$parent" --output "$output/focused.json"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
python tests/e6_native_closure/replay.py --compiler "$candidate" --parent "$parent" --history "$output/historical.json" --output "$output/replay.json"
