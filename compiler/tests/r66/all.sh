#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
exe=$(realpath "$1")
out=$(realpath "$2")
cc=${IDIOM_CC:-gcc}
python3 tests/r66/check.py "$exe"
python3 tests/r66/ownership.py "$exe" "$out/$cc-ownership.json"
python3 tests/r66/patterns.py "$exe" "$out/$cc-patterns.json"
python3 tests/r66/tooling.py "$exe"
sh tests/r66/runtime.sh
