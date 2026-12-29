#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
for cc in gcc clang; do
  for lane in optimized sanitizer; do
    flags='-O2'; linkflags=''; if [ "$lane" = sanitizer ]; then flags='-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie'; linkflags='-no-pie'; fi
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags -I"$root/bootstrap/user_runtime" -c "$root/tests/e6_managed_reconstruction/managed_relay.c" -o "$work/relay.o"
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags $linkflags -I"$root/bootstrap/user_runtime" "$root/tests/e6_managed_reconstruction/runtime.c" "$work/relay.o" -o "$work/test"
    echo "$cc / $lane"
    ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test"
    for spec in 'duplicate:invalid boxed resource contract site' 'missing:missing custom resource contract' 'scalar:scalar resource payload type mismatch' 'wrong-trace:boxed resource payload type mismatch' 'corrupt-trace:boxed resource contract mismatch' 'wrong-origin:resource exit state not admitted by CFG schedule' 'wrong-contract:custom transfer contract mismatch'; do
      arg=${spec%%:*}; message=${spec#*:}; rc=0
      ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/test" "$arg" >"$work/out" 2>"$work/err" || rc=$?
      [ "$rc" = 70 ] && grep -F "IDIOM-RUNTIME-ERROR: $message" "$work/err" >/dev/null || { cat "$work/err"; exit 1; }
    done
    echo 'PASS: 7 invalid contracts/origins rejected'
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread $flags $linkflags -I"$root/bootstrap/user_runtime" "$root/tests/e6_managed_reconstruction/loans.c" -o "$work/loans"
    ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$work/loans"
  done
done
