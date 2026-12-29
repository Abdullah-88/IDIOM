#!/bin/bash
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for mode in O2 Os;do
    clang --target=wasm32 -ffreestanding -$mode -Itests/r93/shim -Ibootstrap/user_runtime -c tests/r93/portable.c -o "$d/tree.wasm"
    node tests/r93/portable.js "$d/tree.wasm"
done
