#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
exe=$(realpath "$1")
out=$(realpath "$2")
export IDIOM_RUNTIME_DIR=$PWD/bootstrap/user_runtime IDIOM_STDLIB_DIR=$PWD/stdlib PYTHONDONTWRITEBYTECODE=1
bad=0
for s in e1 e1b e2 e5e e6a e6b;do
  extra=()
  if [ "$s" = e1 ]; then extra=(--expected-version 'IDIOM 1.0-dev R70-attempt-preview'); fi
  python3 -m idiom."${s}_screen" --compiler "$exe" --output "$out/$s.json" "${extra[@]}" >"$out/$s.log" 2>&1 || bad=1
done
exit "$bad"
