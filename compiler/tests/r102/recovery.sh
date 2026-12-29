#!/bin/bash
set -eu
profile=$(realpath "$1")
cd "$(dirname "$0")/../.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
 "$cc" -std=c99 -O0 -pthread -Ibootstrap/compiler_runtime "-DIDIOM_BOOTSTRAP_C=\"$profile\"" tests/r102/recovery.c -o "$d/check"
 "$d/check"
done
