#!/bin/sh
# Native resource qualification; Python is used only for test orchestration.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-native-resource.sh CANDIDATE PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_native_resource/check.py "$candidate" "$output/focused.json"
(ulimit -n 32; "$candidate" run tests/e6_native_resource/module_example/main.idiom) > "$output/module.log"
grep -Fx 'resource module passed' "$output/module.log"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
python tests/e6_transfer/check.py "$candidate" "$output/transfer.json" --runtime
