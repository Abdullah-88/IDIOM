set -eu
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
for cc in gcc clang;do
    client=gcc
    if [ "$cc" = gcc ];then client=clang;fi
    flags=(-O2 -std=c99 -Ibootstrap/user_runtime -Iextensions)
    "$cc" "${flags[@]}" -c extensions/lifetime100.c -o "$d/export.o"
    "$cc" "${flags[@]}" -c extensions/borrow99.c -o "$d/loan.o"
    "$client" "${flags[@]}" tests/r100/lifetime.c "$d/export.o" "$d/loan.o" -pthread -lm -o "$d/test"
    "$d/test"
    echo PASS "$cc" to "$client" three-origin contracts, partial loan rollback and malformed mapping rejection
done
