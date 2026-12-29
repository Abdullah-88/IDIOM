#!/bin/sh
# Project an actual import/export module from the canonical compiler. The native
# module resolver compiles this projection as one program, not separate objects.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: project-native-wire.sh NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
out=$1
source="$root/idiom/compiler.idiom"
[ "$(grep -c '^    routine s1g031_schema_flat ' "$source")" = 1 ]
mkdir "$out"
trap 'rm -f "$out/.prefix" "$out/.body" "$out/.names"' EXIT
awk 'NR==1{next} /^    routine s1g031_schema_flat /{rest=1} !rest{print}' "$source" > "$out/.prefix"
awk '/^    routine s1g031_schema_flat /{rest=1} rest{print}' "$source" > "$out/.body"
awk '/^    (blueprint|routine) /{print $2}' "$out/.prefix" > "$out/.names"
[ "$(paste -sd ' ' "$out/.names")" = 'JNode StringResult NodeTree EmitSymbol EmitExpr scan_string scan_tree member text_of field_text' ]
{ echo 'module NativeWire contains'; sed 's/^/    export /' "$out/.names"; cat "$out/.prefix"; } > "$out/NativeWire.idiom"
{ head -n 1 "$source"; sed 's/^/    import /;s/$/ from NativeWire/' "$out/.names"; cat "$out/.body"; } > "$out/Compiler.idiom"
