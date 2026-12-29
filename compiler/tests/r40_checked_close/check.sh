#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
runtime="$root/bootstrap/user_runtime"; testdir="$root/tests/r40_checked_close"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT HUP INT TERM
for cc in gcc clang; do
 for mode in standalone shared; do
  for lane in optimized sanitizer; do
   flags='-O2'; link=''; [ "$lane" = optimized ] || { flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie'; link='-no-pie'; }
   opts='-std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread'
   if [ "$mode" = shared ]; then
    "$cc" $opts $flags -I"$runtime" -c "$runtime/idiom_shared_runtime.c" -o "$work/runtime.o"
    "$cc" $opts $flags $link -DR40_SHARED -I"$runtime" "$testdir/driver.c" "$work/runtime.o" -o "$work/test" -Wl,--wrap=close -Wl,--wrap=read
   else
    "$cc" $opts $flags $link -I"$runtime" "$testdir/driver.c" -o "$work/test" -Wl,--wrap=close -Wl,--wrap=read
   fi
   echo "$cc / $mode / $lane"
   (ulimit -n 32; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test")
  done
 done
done
