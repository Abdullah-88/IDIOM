#!/bin/sh
# Fast developer build from the R61 Linux x86-64 compiler.
set -eu
[ "$#" -eq 2 ] || { echo 'usage: build-r62-preview.sh R61_COMPILER NEW_DIR' >&2; exit 2; }
producer=$(realpath "$1")
echo "2aa310decb3e920829cde68e8ec6d56082e34b35939d86faf8c6657161a70edc  $producer" | sha256sum -c -
mkdir -- "$2"
out=$(realpath "$2")
cd "$(dirname "$0")/.."
tools/assemble-native-source.sh --check
"$producer" idiom/compiler.idiom "$out/raw.c"
patch --batch --fuzz=0 --silent -o - "$out/raw.c" <bootstrap/compiler_profile.patch >"$out/profile.c"
gcc -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O0 \
    -I bootstrap/compiler_runtime "-DIDIOM_BOOTSTRAP_C=\"$out/profile.c\"" bootstrap/adapter.c -o "$out/compiler"
"$out/compiler" idiom/compiler.idiom "$out/self.c"
cmp "$out/raw.c" "$out/self.c"
python3 -B tests/r62/grammar.py
python3 -B tests/r62/check.py "$out/compiler"
