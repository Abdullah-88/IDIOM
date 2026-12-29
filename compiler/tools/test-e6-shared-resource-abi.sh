#!/bin/sh
# Reproduce shared-runtime ABI integration with real emitted IDIOM consumers.
# The provider is deliberately handwritten C; this is not native resource lowering.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 2 ] || { echo 'usage: test-e6-shared-resource-abi.sh NATIVE_COMPILER NEW_OUTPUT_DIR' >&2; exit 2; }
compiler=$(realpath "$1")
mkdir "$2"; out=$(realpath "$2")
cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
IDIOM_RABI_RUNTIME_DIR="$root/bootstrap/user_runtime" tools/test-e6-native-call-abi.sh > "$out/runtime.log" 2>&1
cat "$out/runtime.log"
python3 tests/e6_shared_resource_abi/check.py --compiler "$compiler" --output "$out/shared.json"
python3 -m idiom.e3d_separate_screen --compiler "$compiler" --output "$out/e3d.json"
for stage in a b c d; do
    python3 -m "idiom.e4${stage}_screen" --compiler "$compiler" --output "$out/e4${stage}.json"
done
