#!/bin/sh
# New experimental and development tooling; does not rebuild or change the compiler.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || { echo 'Usage: tools/test-early-e6-e8-next.sh NEW_OUTPUT_DIRECTORY [--tsan]' >&2; exit 2; }
[ "$#" -eq 1 ] || [ "$2" = --tsan ] || exit 2
mkdir "$1";out=$(realpath "$1");work=$(mktemp -d);trap 'rm -rf "$work"' EXIT HUP INT TERM
python3 -m idiom.early_e6_e8_next_screen --output "$out/screen.json"
python3 - "$out" <<'PY'
import json,sys
from pathlib import Path
from idiom.abi_probe import screen
from idiom.__main__ import ROOT,select
for cc in ('gcc','clang'):
    exe,_=select(ROOT/'build/native',cc);r=screen(exe);(Path(sys.argv[1])/f'abi-{cc}.json').write_text(json.dumps(r,indent=2)+'\n');print(cc,'ABI',sum(x['passed'] for x in r),len(r));assert all(x['passed'] for x in r)
PY
for cc in gcc clang; do
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O2 -I experiments/e6c tests/early_e6_e8/task_scope.c -o "$work/scope-$cc"
    timeout 30 "$work/scope-$cc" >"$out/scope-$cc.log"
    cat "$out/scope-$cc.log"
    exe=build/native/idiom; [ "$cc" = gcc ] || exe=build/native/idiom-clang
    for test in negative_outer_mutation negative_outer_move; do
        if "$exe" check "tests/e6b_recovery/$test.idiom" >"$out/$cc-$test.stdout" 2>"$out/$cc-$test.stderr"; then echo 'unexpected outer storage admission' >&2; exit 1; else [ "$?" -eq 2 ]; fi
        grep -q '^IDIOM-S1|E4B-P002|' "$out/$cc-$test.stderr"
    done
done
clang -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O1 -g -fsanitize=address,undefined -I experiments/e6c tests/early_e6_e8/task_scope.c -o "$work/scope-san"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 30 "$work/scope-san" >"$out/scope-san.log"
cat "$out/scope-san.log"
if [ "$#" -eq 2 ]; then
    gcc -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O1 -g -fsanitize=thread -I experiments/e6c tests/early_e6_e8/task_scope.c -o "$work/scope-tsan"
    TSAN_OPTIONS=halt_on_error=1 timeout 30 "$work/scope-tsan" >"$out/scope-tsan.log" 2>&1
    cat "$out/scope-tsan.log"
fi
tools/test-e6b-storage.sh >"$out/storage.log"
cat "$out/storage.log"
