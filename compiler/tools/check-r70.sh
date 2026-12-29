#!/bin/sh
set -eu
exe=$(realpath "$1")
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
tools/assemble-native-source.sh --check
"$exe" version
python3 tests/powers/check.py "$exe"
python3 tests/r70/check.py "$exe"
python3 tests/r69/check.py "$exe"
python3 tests/r70/apps.py "$exe"
