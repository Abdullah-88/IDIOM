#!/bin/bash
set -eu
[ "$#" = 3 ] || { echo 'Usage: check.sh NATIVE_GCC NATIVE_CLANG NEW_OUTPUT_DIRECTORY' >&2; exit 2; }
C_GCC=$(realpath "$1"); C_CLANG=$(realpath "$2"); mkdir "$3"; B=$(realpath "$3")
R=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd); cd "$R"
export PYTHONPATH="$R" IDIOM_RUNTIME_DIR="$R/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$R/stdlib" ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1
for frontend in gcc clang; do
 C=$C_GCC; [ "$frontend" != clang ] || C=$C_CLANG
 for f in json_arrays task_reuse; do
  opts=(); if [ "$f" = json_arrays ]; then opts=(--ownership-required); fi
  "$C" emit "${opts[@]}" "tests/r36_cross/$f.idiom" "$B/$f-$frontend.c"
  echo "PASS $frontend $f emit"
  if [ "$f" = json_arrays ]; then "$C" emit "tests/r36_cross/$f.idiom" "$B/$f-$frontend-ordinary.c"; cmp "$B/$f-$frontend.c" "$B/$f-$frontend-ordinary.c"; echo "PASS $frontend strict parity"; fi
  for cc in gcc clang; do
   flags=(-O2); if [ "$cc" = clang ]; then flags=(-O1 -fsanitize=address,undefined -fno-omit-frame-pointer); fi
   "$cc" -std=c99 -pedantic-errors -pthread "${flags[@]}" -I "$IDIOM_RUNTIME_DIR" "$B/$f-$frontend.c" -o "$B/$f-$frontend-$cc"
   "$B/$f-$frontend-$cc" > "$B/$f-$frontend-$cc.out"; cmp "tests/r36_cross/$f.expected" "$B/$f-$frontend-$cc.out"; echo "PASS $frontend $f $cc execution"
  done
 done
 if "$C" check --ownership-required tests/r36_cross/task_reuse.idiom >"$B/task-fence-$frontend.out" 2>"$B/task-fence-$frontend.err"; then exit 1; fi
 grep -Fx 'IDIOM-S1|E6B-ADM001|0|0' "$B/task-fence-$frontend.err"; echo "PASS $frontend task ownership fence"
 python tests/r36_cross/json_oracle.py "$C" "$B/json-oracle-$frontend"
 python tests/r36_cross/editor.py "$C" "$B/editor-$frontend.json"
done
sed 's/"idiom_stage0_runtime.h"/"idiom_shared_runtime.h"/' tests/r36_cross/task_marks.c > "$B/task_marks_shared.c"
for cc in gcc clang; do
 for mode in optimized san; do
  opts=(-O2); if [ "$mode" = san ]; then opts=(-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer); fi
  for link in standalone shared; do
   inputs=(tests/r36_cross/task_marks.c); if [ "$link" = shared ]; then inputs=("$B/task_marks_shared.c" "$IDIOM_RUNTIME_DIR/idiom_shared_runtime.c"); fi
   x="$B/task-marks-$cc-$mode-$link"; "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "${opts[@]}" -I "$IDIOM_RUNTIME_DIR" "${inputs[@]}" -o "$x"; timeout 50 "$x"; echo "PASS $cc $mode $link"
  done
 done
done
