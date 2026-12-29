#!/bin/sh
# Native provenance qualification; Python is independent verification only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-provenance.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_provenance/check.py "$candidate" "$parent" "$output/provenance"
python tests/e6_buffer/check.py "$candidate" "$output/buffer"
python tests/e6_composable/check.py "$candidate" "$output/composable" --parent "$parent"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --historical --gate --workers 2 --output "$output/historical.json"
