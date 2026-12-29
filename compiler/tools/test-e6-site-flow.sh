#!/bin/sh
# Native correlated cleanup qualification. Python is independent verification only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-site-flow.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_site_flow/check.py "$candidate" "$parent" "$output/focused"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --historical --gate --workers 2 --output "$output/historical.json"
