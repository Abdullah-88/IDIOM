#!/bin/bash
set -eu
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
for cc in gcc clang;do
    other=gcc
    if [ "$cc" = gcc ];then other=clang;fi
    "$other" -std=c99 -O2 -pedantic-errors -Ibootstrap/user_runtime -c tests/r86/owner.c -o "$out/owner.o"
    "$cc" -std=c99 -O1 -g -pthread -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie -Ibootstrap/user_runtime tests/r86/mixed.c "$out/owner.o" -lm -o "$out/test"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$out/test"
done
