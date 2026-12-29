#!/bin/bash
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cat >"$d/decl.h" <<'HDR'
struct fake_file;
int fgetc(struct fake_file *);
int ferror(struct fake_file *);
int printf(const char *,...);
int puts(const char *);
HDR
for cc in gcc clang;do
    exe=$1
    if [ "$cc" = clang ];then exe=$2;fi
    "$exe" emit --ownership-required examples/r98/tree.idiom "$d/$cc.c"
    for target in aarch64-linux-gnu riscv64-linux-gnu armv7-linux-gnueabihf powerpc64-linux-gnu s390x-linux-gnu mips64el-linux-gnuabi64 loongarch64-linux-gnu sparc64-linux-gnu riscv32-linux-gnu powerpc-linux-gnu;do
        clang --target="$target" -std=c99 -O2 -ffreestanding -Itests/r93/shim -Ibootstrap/user_runtime -include "$d/decl.h" -c "$d/$cc.c" -o "$d/unit.o"
        readelf -h "$d/unit.o" |grep -E 'Machine:|Data:'
        echo PASS "$cc" emission "$target" object only
    done
    "$cc" -no-pie -std=c99 -O1 -g -fsanitize=address,undefined -Ibootstrap/user_runtime "$d/$cc.c" -o "$d/tree"
    export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1
    args=()
    for ((i=0;i<257;i++));do args+=(/dev/zero);done
    printf "%s\n" true false 257 256 -1 0 0 -1 >"$d/expected"
    "$d/tree" "${args[@]}" >"$d/out"
    cmp "$d/expected" "$d/out"
    test "$("$d/tree" "${args[@]}" /dev/null/missing)" = failed
    echo PASS "$cc" Linux x86-64 sanitized merge of 257 dual-file nodes and failed acquisition
done
cmp "$d/gcc.c" "$d/clang.c"
