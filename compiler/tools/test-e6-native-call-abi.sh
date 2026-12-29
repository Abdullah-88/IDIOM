#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
fixture=$root/tests/e6_native_call_abi
runtime=${IDIOM_RABI_RUNTIME_DIR:-$root/bootstrap/user_runtime}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
for cc in ${IDIOM_RABI_CCS:-gcc clang}; do
    for lane in optimized sanitizer; do
        case $lane in optimized) flags='-O2'; linkflags='';; sanitizer) flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie'; linkflags='-no-pie';; esac
        echo "$cc / $lane"
        # Flags are intentional separate words. Compile routine independently.
        "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags -I"$root/bootstrap/user_runtime" -I"$runtime" -c "$fixture/routines.c" -o "$work/routines.o"
        "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags $linkflags -I"$root/bootstrap/user_runtime" -I"$runtime" "$fixture/driver.c" "$work/routines.o" -o "$work/test"
        (ulimit -n 32; ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test")
    done
done
