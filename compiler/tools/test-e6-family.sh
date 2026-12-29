#!/bin/sh
# Native file-backed nominal-family qualification. Python is verification only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-family.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_family/check.py "$candidate" "$output/family"
# The previous module-boundary rejection has been superseded by qualified families.
(ulimit -n 32; "$candidate" run --ownership-required tests/e6_family/module_probe/main.idiom) > "$output/family-module.log"
grep -Fx 'resource module passed' "$output/family-module.log"
./tools/test-e6-contract.sh "$candidate" "$parent" "$output/inherited"
