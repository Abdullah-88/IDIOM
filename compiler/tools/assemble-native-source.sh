#!/bin/sh
# Exact source assembly; not separate semantic compilation.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
parts="$root/idiom/source-parts"
set -- "$@"
[ "$#" -le 1 ] || { echo 'Usage: assemble-native-source.sh [--check]' >&2; exit 2; }
mode=${1:-emit}
case $mode in emit|--check) ;; *) exit 2;; esac
names='00-schema-and-primitives.part 10-c99-lowering.part 20-layout-and-validation.part 30-lexer-and-parser.part 40-generics.part 50-resource-admission.part 60-operation-cfg-and-cleanup.part 70-driver-and-pipeline.part'
cd "$parts"
# The inventory is fixed and regular. No symlinks or unexpected checksum entries.
for f in $names; do [ -f "$f" ] && [ ! -L "$f" ] || exit 3; done
[ -f SHA256SUMS ] && [ ! -L SHA256SUMS ] || exit 3
[ "$(awk '{print $2}' SHA256SUMS | paste -sd ' ' -)" = "$names" ] || exit 3
sha256sum --check --strict --status SHA256SUMS
# The monolithic mirror remains available for older seed and developer tools.
if [ "$mode" = --check ]; then cat $names | cmp -s - "$root/idiom/compiler.idiom"; else cat $names; fi
