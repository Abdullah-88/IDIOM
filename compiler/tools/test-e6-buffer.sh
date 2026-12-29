#!/bin/sh
# Native mixed resource conformance. Python is independent test tooling only.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 3 ] || { echo 'usage: test-e6-buffer.sh CANDIDATE EXACT_PARENT NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
candidate=$(realpath "$1"); parent=$(realpath "$2"); output=$(realpath -m "$3")
mkdir "$output"; cd "$root"
export PYTHONPATH="$root${PYTHONPATH:+:$PYTHONPATH}"
export IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib"
export ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1
python tests/e6_buffer/check.py "$candidate" "$output/focused"
for cc in gcc clang; do
    for mode in plain san; do
        flags=''; [ "$mode" = plain ] || flags='-fsanitize=address,undefined -fno-omit-frame-pointer -fno-pie -no-pie'
        exe="$output/runtime-$cc-$mode"
        # flags contains fixed options, not user input
        "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O0 $flags -I bootstrap/user_runtime tests/e6_buffer/runtime.c -o "$exe"
        (ulimit -n 32; "$exe") > "$exe.log" 2>&1
        grep -Fx 'mixed runtime passed' "$exe.log"
        for case in wrong-kind duplicate-kind corrupt-kind; do
            rc=0; "$exe" "$case" > "$exe-$case.log" 2>&1 || rc=$?
            echo "$rc" >> "$exe-$case.log"
            [ "$rc" -eq 70 ]; grep -F 'IDIOM-RUNTIME-ERROR:' "$exe-$case.log"
        done
    done
done
python -m idiom.e6b_completion_screen --compiler "$candidate" --parent "$parent" --historical --gate --workers 2 --output "$output/historical.json"
