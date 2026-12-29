#!/bin/sh
# Native runtime experiment; Python only orchestrates the separate-object tests.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
compiler=${1:-"$root/build/native/idiom"}
compiler=$(realpath "$compiler")
[ "$#" -le 2 ] || { echo 'Usage: tools/test-contexts.sh [COMPILER] [--tsan]' >&2; exit 2; }
if [ "$#" -eq 2 ] && [ "$2" != --tsan ]; then echo 'Expected --tsan' >&2; exit 2; fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
"$compiler" emit tests/e5c/worker.idiom "$work/worker.c"
for cc in gcc clang; do
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O2 -I bootstrap/user_runtime -I experiments/e5c -I "$work" tests/e5c/runtime_stress.c -o "$work/stress-$cc"
    timeout 25 "$work/stress-$cc"
done
clang -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -I bootstrap/user_runtime -I experiments/e5c -I "$work" tests/e5c/runtime_stress.c -o "$work/stress-san"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 25 "$work/stress-san"
if [ "$#" -eq 2 ]; then
    gcc -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O1 -g -fsanitize=thread -I bootstrap/user_runtime -I experiments/e5c -I "$work" tests/e5c/runtime_stress.c -o "$work/stress-tsan"
    TSAN_OPTIONS=halt_on_error=1 timeout 25 "$work/stress-tsan"
fi
for cc in gcc clang; do
    dest="$work/separate-$cc"
    python -m idiom.e3d_separate --compiler "$compiler" --entry tests/e5c/separate/main.idiom --output "$dest" --cc "$cc"
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -I "$dest/runtime" tests/e5c/separate_stress.c "$dest/leaf-Worker/module.o" "$dest/runtime/module.o" -o "$work/separate-stress-$cc"
    timeout 25 "$work/separate-stress-$cc"
done
dest="$work/separate-san"
python -m idiom.e3d_separate --compiler "$compiler" --entry tests/e5c/separate/main.idiom --output "$dest" --cc clang --sanitize
clang -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -fsanitize=address,undefined -fno-omit-frame-pointer -I "$dest/runtime" tests/e5c/separate_stress.c "$dest/leaf-Worker/module.o" "$dest/runtime/module.o" -o "$work/separate-stress-san"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 25 "$work/separate-stress-san"
python -m idiom.effect_inventory --compiler "$compiler" --source tests/e5c/effects.idiom --output "$work/effects.json"
python - "$work/effects.json" <<'PY'
import sys,json
rows={r['native_identity']:r for r in json.load(open(sys.argv[1]))['routines']}
assert rows['idiom_r_recursive']['reachable_raises_including_caught']==['FirstFailure','SecondFailure']
assert rows['idiom_r_reader']['direct_raises']==['FileReadFailure']
assert rows['idiom_r_main']['reachable_raises_including_caught']==['FileReadFailure','FirstFailure','SecondFailure']
assert rows['idiom_r_main']['observed_handler_types']==['FileReadFailure','FirstFailure','SecondFailure']
print('PASS recursive call graph, checked builtin and handler inventory')
PY
