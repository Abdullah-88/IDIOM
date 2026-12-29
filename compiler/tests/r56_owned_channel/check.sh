#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
for cc in gcc clang; do
 flags='-O2'; [ "$cc" = gcc ] || flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie'
 "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags -I"$root/experiments/e6c" "$root/tests/r56_owned_channel/driver.c" -o "$work/test"
 echo "$cc"; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 45 "$work/test"
done
