#!/bin/bash
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    "$cc" -pthread -std=c11 -g -O1 -fsanitize=address,undefined -no-pie -Iextensions -Ibootstrap/user_runtime tests/r96/events.c -o "$d/events"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$d/events"
    "$cc" -pthread -std=c11 -g -O1 -fsanitize=address,undefined -no-pie -Iextensions tests/r96/leases.c -o "$d/locks"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$d/locks"
done
