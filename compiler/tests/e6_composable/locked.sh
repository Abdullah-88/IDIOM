#!/bin/sh
# Verify a nominal-family graph through the native locked project workflow.
set -eu
[ "$#" = 1 ] || { echo 'usage: locked.sh CANDIDATE' >&2; exit 2; }
compiler=$(realpath "$1")
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT HUP INT TERM
cd "$w"; "$compiler" new FamilyProject; cd FamilyProject
cp "$root/tests/e6_composable/modules/Alpha.idiom" "$root/tests/e6_composable/modules/Beta.idiom" src/
cp "$root/tests/e6_composable/modules/qualified.idiom" src/main.idiom
"$compiler" lock
"$compiler" check --ownership-required --project --locked
result=$("$compiler" run --ownership-required --project --locked)
expected=$(printf '0\n-1\n0\n-1')
[ "$result" = "$expected" ]; printf '%s\n' "$result"
"$compiler" graph
