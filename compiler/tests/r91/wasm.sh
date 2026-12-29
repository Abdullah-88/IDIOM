#!/bin/bash
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
clang --target=wasm32 -ffreestanding -O3 -Ibootstrap/user_runtime -c tests/r91/wasm.c -o "$tmp/batch.wasm"
node tests/r91/wasm.js "$tmp/batch.wasm"
