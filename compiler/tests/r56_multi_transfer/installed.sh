#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
[ "$#" -eq 1 ]; installed=$1; work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
for fmt in tar deb; do
 rt="$installed/$fmt/share/idiom/runtime"; [ "$fmt" = tar ] || rt="$installed/$fmt/usr/share/idiom/runtime"
 for mode in header shared; do
  opts='-D_POSIX_C_SOURCE=200809L -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O2'
  t="$root/tests/r56_multi_transfer"
  if [ "$mode" = header ]; then gcc $opts -I"$rt" "$t/driver.c" -o "$work/test"; else gcc $opts -DR56_SHARED -include "$t/allocator.h" -I"$rt" "$t/driver.c" "$rt/idiom_shared_runtime.c" -o "$work/test"; fi
  echo "$fmt / $mode"; (ulimit -n 32; "$work/test"); (ulimit -n 128; "$work/test" boundary)
 done
done
