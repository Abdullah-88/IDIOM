#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
runtime="$root/bootstrap/user_runtime"; testdir="$root/tests/e6_r35_bridge"
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT HUP INT TERM
for cc in gcc clang; do
    for mode in standalone shared; do
        for lane in optimized sanitizer; do
            flags='-O2'; link=''; [ "$lane" = optimized ] || { flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie'; link='-no-pie'; }
            opts='-std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread'
            "$cc" $opts $flags -I"$runtime" -c "$testdir/callee.c" -o "$work/callee.o"
            if [ "$mode" = shared ]; then
                "$cc" $opts $flags -I"$runtime" -c "$runtime/idiom_shared_runtime.c" -o "$work/runtime.o"
                "$cc" $opts $flags $link -DR35_SHARED -I"$runtime" "$testdir/driver.c" "$work/callee.o" "$work/runtime.o" -o "$work/test"
            else
                "$cc" $opts $flags $link -I"$runtime" "$testdir/driver.c" "$work/callee.o" -o "$work/test"
            fi
            echo "$cc / $mode / $lane"
            (ulimit -n 32; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test")
        done
    done
done
