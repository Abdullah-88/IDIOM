#!/bin/sh
# Fast developer build from the R62 Linux x86-64 compiler.
set -eu
[ "$#" -eq 2 ] || { echo 'usage: build-r63-preview.sh R62_COMPILER NEW_DIR' >&2; exit 2; }
producer=$(realpath "$1")
echo "ae64c30ce58c3b0c088caec4a4a80037f5e6ad74a8d4ecd4055aad9fb67cb31f  $producer" | sha256sum -c -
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
python3 -B tests/r63/check.py "$out/compiler"
