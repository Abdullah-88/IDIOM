set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    "$cc" -Ibootstrap/user_runtime -no-pie -pthread -fsanitize=address,undefined tests/r99/events.c -o "$d/events"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$d/events"
    "$cc" -O1 -Ibootstrap/user_runtime -no-pie -fsanitize=address,undefined tests/r99/tree.c -o "$d/tree"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$d/tree"
    "$cc" -O1 -Ibootstrap/user_runtime -no-pie -pthread -fsanitize=address,undefined tests/r99/graph.c -o "$d/graph"
    ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 "$d/graph"
    echo PASS "$cc" runtime DAG 259 nodes, 257 predecessors, owned trees, cycle and failure handling
    echo PASS "$cc" four nested transaction outcomes at depth 4096
    echo PASS "$cc" sanitized mixed event selection and cancellation without leak checks
done
for cc in gcc clang;do
    other=clang
    if [ "$cc" = clang ];then other=gcc;fi
    flags=(-Ibootstrap/user_runtime -Iextensions -std=c99 -O1)
    "$cc" "${flags[@]}" -c extensions/borrow99.c -o "$d/provider.o"
    "$other" "${flags[@]}" tests/r99/borrow.c "$d/provider.o" -lm -pthread -o "$d/client"
    "$d/client"
    echo PASS "$cc" to "$other" three-family selection and stale loan refusal
done
