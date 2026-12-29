#!/bin/sh
# Native resource contract qualification; Python only used for independent tests.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-contract.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_lexical/check.py "$candidate" "$output/lexical/focused.json"
python tests/e6_resource_flow/check.py "$candidate" "$output/flow/focused.json"
python tests/e6_contract/check.py "$candidate" "$output/contracts" --reports "$output/lexical" "$output/flow"
(ulimit -n 32; "$candidate" run --ownership-required tests/e6_lexical/module_example/main.idiom) > "$output/module.log"
grep -Fx 'resource module passed' "$output/module.log"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
