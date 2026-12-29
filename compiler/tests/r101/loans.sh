set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
cp examples/r101/loans.idiom "$d/source.idiom"
python3 tools/lifetime101.py "$d/source.idiom" "$d/choice.h" Ledger=51 Journal=52
sed -i 's/book as left/book as first/' "$d/source.idiom"
if python3 tools/lifetime101.py "$d/source.idiom" "$d/bad.h" Ledger=51 Journal=52 2>"$d/error";then exit 1;fi
grep -q 'incompatible borrowed origin' "$d/error"
test ! -e "$d/bad.h"
rm "$d/source.idiom"
for cc in gcc clang;do
    client=gcc
    if [ "$cc" = gcc ];then client=clang;fi
    flags=(-std=c99 -O2 -Ibootstrap/user_runtime -Iextensions -I"$d")
    "$cc" "${flags[@]}" -c extensions/lifetime100.c -o "$d/lifetime.o"
    "$cc" "${flags[@]}" -c extensions/borrow99.c -o "$d/borrow.o"
    "$client" "${flags[@]}" tests/r101/loans.c "$d/lifetime.o" "$d/borrow.o" -pthread -lm -o "$d/test"
    "$d/test"
    echo PASS "$cc" to "$client" typed mixed-family source contract, two conditional results, invalid field refusal
done
