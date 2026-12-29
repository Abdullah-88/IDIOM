#!/bin/bash
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    exe=$1
    if [ "$cc" = clang ];then exe=$2;fi
    "$exe" emit --ownership-required examples/r96/tree.idiom "$d/generated.c"
    for linkage in -static -pie;do
        "$cc" -O2 -std=c99 "$linkage" -Ibootstrap/user_runtime -I"$d" tests/r96/fail.c -o "$d/run"
        "$d/run" >"$d/log" 2>"$d/result"
        head -4 "$d/log" |diff - <(printf '%s\n' -1 0 0 -1)
        test "$(grep -cx failed "$d/log")" = "$(cut -d' ' -f3 "$d/result")"
        echo "$cc $linkage $(cat "$d/result")"
    done
done
