#!/bin/bash
set -eu
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
for cc in gcc clang;do
    for test in grow stress tree;do
        "$cc" -std=c99 -O1 -g -pthread -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie -Ibootstrap/user_runtime -Iextensions tests/r89/"$test".c -lm -o "$out/test"
        ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$out/test"
    done
done
