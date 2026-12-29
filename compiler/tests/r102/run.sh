#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
 "$cc" -std=c99 -O1 -pthread -Iextensions -Ibootstrap/user_runtime -fsanitize=address,undefined -no-pie tests/r102/state.c -o "$d/state"
 ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 "$d/state"
 for path in extensions bootstrap/user_runtime;do
 echo "$cc $path"
 "$cc" -std=c99 -O1 -pthread -I"$path" -Ibootstrap/user_runtime -fsanitize=address,undefined -no-pie tests/r102/check.c -o "$d/check"
 ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 timeout 20 "$d/check"
 done
done
