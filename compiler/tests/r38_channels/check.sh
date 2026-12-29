#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT HUP INT TERM
for cc in gcc clang; do
 for src in tests/r38_channels/cancel.c tests/early_e6_e8/channel.c tests/early_e6_e8/task_scope.c; do
  printf '%s %s\n' "$cc" "$src"
  "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O2 -I "$root/experiments/e6c" "$root/$src" -o "$tmp/probe"
  timeout 30 "$tmp/probe"
 done
done
clang -std=c99 -pedantic-errors -pthread -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -I "$root/experiments/e6c" "$root/tests/r38_channels/cancel.c" -o "$tmp/probe"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 30 "$tmp/probe"
