#!/bin/bash
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for cc in gcc clang;do
    "$cc" -std=c99 -O1 -g -fsanitize=address,undefined -no-pie -Ibootstrap/user_runtime tests/r92/fault.c -o "$tmp/test"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$tmp/test"
done
