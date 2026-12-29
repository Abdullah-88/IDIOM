#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: project-native-schema.sh NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
out=$1
source="$root/idiom/compiler.idiom"
mkdir "$out"
trap 'rm -f "$out/.wire" "$out/.schema" "$out/.allocation" "$out/.body" "$out/.wire-names" "$out/.schema-names" "$out/.allocation-names"' EXIT
awk 'NR==1{next} /^    routine s1g031_schema_flat /{rest=1} !rest{print}' "$source" > "$out/.wire"
awk '/^    routine s1g031_schema_flat /{part=1} /^    blueprint S1G031Allocation defines$/{part=0} part{print}' "$source" > "$out/.schema"
awk '/^    blueprint S1G031Allocation defines$/{part=1} /^    blueprint GLLayout defines$/{part=0} part{print}' "$source" > "$out/.allocation"
awk '/^    blueprint GLLayout defines$/{part=1} part{print}' "$source" > "$out/.body"
for part in wire schema allocation; do awk '/^    (blueprint|routine) /{print $2}' "$out/.$part" > "$out/.$part-names"; done
[ "$(paste -sd ' ' "$out/.wire-names")" = 'JNode StringResult NodeTree EmitSymbol EmitExpr scan_string scan_tree member text_of field_text' ]
[ "$(paste -sd ' ' "$out/.schema-names")" = 's1g031_schema_flat s1g031_schema_unique abi_find_unique' ]
[ "$(paste -sd ' ' "$out/.allocation-names")" = 'S1G031Allocation guard_count_children guard_alloc_bad guard_alloc_span guard_temp guard_symbol' ]
{ echo 'module NativeWire contains'; sed 's/^/    export /' "$out/.wire-names"; cat "$out/.wire"; } > "$out/NativeWire.idiom"
{ echo 'module NativeSchema contains'; sed 's/^/    export /' "$out/.schema-names"; echo '    import JNode from NativeWire'; echo '    import field_text from NativeWire'; cat "$out/.schema"; } > "$out/NativeSchema.idiom"
{ echo 'module NativeAllocation contains'; sed 's/^/    export /' "$out/.allocation-names"; echo '    import JNode from NativeWire'; echo '    import field_text from NativeWire'; echo '    import s1g031_schema_unique from NativeSchema'; cat "$out/.allocation"; } > "$out/NativeAllocation.idiom"
{ head -n 1 "$source"; sed 's/^/    import /;s/$/ from NativeWire/' "$out/.wire-names"; sed 's/^/    import /;s/$/ from NativeSchema/' "$out/.schema-names"; sed 's/^/    import /;s/$/ from NativeAllocation/' "$out/.allocation-names"; cat "$out/.body"; } > "$out/Compiler.idiom"
