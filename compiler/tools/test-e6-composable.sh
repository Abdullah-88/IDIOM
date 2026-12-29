#!/bin/sh
# Nominal module and binding-exit qualification; Python is verification only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-composable.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_composable/check.py "$candidate" "$output/composable" --parent "$parent"
tests/e6_composable/locked.sh "$candidate" > "$output/locked-project.log"
python -m idiom.e3b_screen --compiler "$candidate" --output "$output/e3b.json"
python -m idiom.e3c_screen --compiler "$candidate" --output "$output/e3c.json"
python -m idiom.e3d_screen --compiler "$candidate" --output "$output/e3d.json"
./tools/test-e6-family.sh "$candidate" "$parent" "$output/inherited"
