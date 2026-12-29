#!/bin/bash
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cat >"$d/string.h" <<'HDR'
#include <stddef.h>
void *memcpy(void *, const void *,size_t);
int memcmp(const void *,const void *,size_t);
HDR
for target in i386-linux-gnu aarch64-linux-gnu riscv64-linux-gnu armv7-linux-gnueabihf powerpc64-linux-gnu s390x-linux-gnu mips64el-linux-gnuabi64 loongarch64-linux-gnu sparc64-linux-gnu riscv32-linux-gnu powerpc-linux-gnu;do
    for unit in borrow99 lifetime100;do
        clang --target="$target" -std=c99 -ffreestanding -I"$d" -Ibootstrap/user_runtime -O2 -c "extensions/$unit.c" -o "$d/$unit.o"
        readelf -h "$d/$unit.o" |grep -E 'Machine:|Data:'
    done
    echo PASS "$target" loan and lifetime provider objects only
done
for cc in gcc clang;do
    exe=$1
    if [ "$cc" = clang ];then exe=$2;fi
    for unit in tree graph;do
        "$exe" emit --ownership-required "examples/r100/$unit.idiom" "$d/$cc-$unit.c"
        for mode in -static -pie;do
            "$cc" -std=c99 -O2 -pthread -Ibootstrap/user_runtime "$mode" "$d/$cc-$unit.c" -lm -o "$d/app"
            if [ "$unit" = graph ];then
                "$d/app" 1:tail :root >"$d/out"
                for label in root tail;do printf 'parent\n1\n%s\n0\nparent\n1\n%s\n0\n%s\n0\n' "$label" "$label" "$label";done >"$d/expected"
            else
                "$d/app" /dev/null/missing /dev/zero >"$d/out"
                printf '%s\n' skipped true false 2 1 -1 0 0 -1 >"$d/expected"
            fi
            cmp "$d/out" "$d/expected"
            echo PASS "$cc" "$mode" native Linux x86-64 "$unit"
        done
    done
done
for unit in tree graph;do cmp "$d/gcc-$unit.c" "$d/clang-$unit.c";done
