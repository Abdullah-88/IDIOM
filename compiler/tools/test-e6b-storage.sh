#!/bin/sh
# Experimental stable-cell runtime tests, not compiler feature admission.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
w=$(mktemp -d);trap 'rm -rf -- "$w"' EXIT HUP INT TERM
for cc in gcc clang; do
    for opt in O0 O2 san; do
        case $opt in san) set -- -O1 -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie;; *) set -- "-$opt";; esac
        "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "$@" -I "$root/bootstrap/user_runtime" "$root/experiments/e6b_storage/stable_cells.c" -o "$w/program"
        printf '%s %s: ' "$cc" "$opt"
        ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$w/program"
    done
done
