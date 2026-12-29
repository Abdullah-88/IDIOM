#!/bin/bash
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    exe=$1
    if [ "$cc" = clang ];then exe=$2;fi
    for unit in graph recovery channel;do
        "$exe" emit --ownership-required "examples/r101/$unit.idiom" "$d/$cc-$unit.c"
        for mode in -static -pie;do
            "$cc" -std=c99 -pthread -O2 "$mode" -Ibootstrap/user_runtime "$d/$cc-$unit.c" -lm -o "$d/app"
            case "$unit" in
                graph)
                    args=()
                    for ((i=0;i<133;i++));do args+=(":$i");done
                    "$d/app" "${args[@]}" >"$d/out"
                    for ((i=0;i<133;i++));do printf 'parent\n1\n%d\n0\nparent\n1\n%d\n0\n%d\n0\n' "$i" "$i" "$i";done >"$d/expected"
                    cmp "$d/expected" "$d/out"
                    ;;
                recovery)
                    "$d/app" /dev/zero /dev/null/missing >"$d/out"
                    printf '%s\n' skipped 'second skipped' true false 2 0 -1 0 0 -1 >"$d/expected"
                    cmp "$d/expected" "$d/out"
                    ;;
                channel)
                    "$d/app" >"$d/out"
                    grep -qx '[012]' <(head -1 "$d/out")
                    printf '42\nready\n' >"$d/expected"
                    cmp "$d/expected" <(tail -n+2 "$d/out")
                    ;;
            esac
            echo PASS "$cc" "$mode" R101 Linux x86-64 "$unit"
        done
    done
done
for unit in graph recovery channel;do cmp "$d/gcc-$unit.c" "$d/clang-$unit.c";done
