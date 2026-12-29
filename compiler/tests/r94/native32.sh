#!/bin/bash
set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    "$cc" -m32 -ffreestanding -fno-pie -nostdlib -static -fno-stack-protector -O2 -Itests/r93/shim -Ibootstrap/user_runtime tests/r94/native32.c -o "$d/tree"
    readelf -h "$d/tree" |grep -q ELF32
    echo PASS "$cc" freestanding Linux i386 ELF32 link only
    "$cc" -m64 -ffreestanding -fno-pie -nostdlib -static -fno-stack-protector -O2 -Itests/r93/shim -Ibootstrap/user_runtime tests/r94/native32.c -o "$d/native"
    "$d/native"
    echo PASS "$cc" Linux x86-64 freestanding file tree, 139 trials with real descriptors and test allocator
done
