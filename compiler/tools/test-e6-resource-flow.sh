#!/bin/sh
# Native resource-flow qualification; Python is independent test tooling only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-resource-flow.sh CANDIDATE PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
python tests/e6_resource_flow/check.py "$candidate" "$output/focused.json"
(ulimit -n 32; "$candidate" run --ownership-required tests/e6_native_resource/module_example/main.idiom) > "$output/module.log"
grep -Fx 'resource module passed' "$output/module.log"
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --output "$output/historical.json" --historical --gate
python tests/e6_transfer/check.py "$candidate" "$output/transfer.json" --runtime
python tests/e6_n3/check.py --compiler "$candidate" --output "$output/n3.json"
python tests/e6_nested/check.py "$candidate" "$output/nested.json"
python tests/e3d/nested_objects/check.py --compiler "$candidate" --output "$output/separate-nested.json"
python -m idiom.e3d_separate_screen --compiler "$candidate" --output "$output/separate-inherited.json"
python -m idiom.e1_e5_platform_screen --compiler "$candidate" --output "$output/platform.json"
