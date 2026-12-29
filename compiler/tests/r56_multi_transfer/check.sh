#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
testdir="$root/tests/r56_multi_transfer"; runtime="$root/bootstrap/user_runtime"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
for cc in gcc clang; do
  flags='-O2'; [ "$cc" = gcc ] || flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie'
  for mode in header shared; do
    opts='-D_POSIX_C_SOURCE=200809L -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread'
    if [ "$mode" = shared ]; then
      "$cc" $opts $flags -DR56_SHARED -include "$testdir/allocator.h" -I"$runtime" "$testdir/driver.c" "$runtime/idiom_shared_runtime.c" -o "$work/test"
    else
      "$cc" $opts $flags -I"$runtime" "$testdir/driver.c" -o "$work/test"
    fi
    echo "$cc / $mode"
    (ulimit -n 32; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test")
    (ulimit -n 128; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test" boundary)
  done
done
