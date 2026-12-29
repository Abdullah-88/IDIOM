#!/bin/sh
# Development reproduction from the archived R23-qualified compiler.
# Does not constitute a fresh pinned-seed bootstrap.
set -eu
[ "$#" -eq 2 ] || { echo 'Usage: rebuild-r24-from-r23.sh R23_COMPILER NEW_DIRECTORY' >&2; exit 2; }
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
producer=$(realpath "$1")
[ -x "$producer" ] || exit 2
[ "$(sha256sum "$producer" | cut -d' ' -f1)" = '59098cedfd7d8464e3f259ec028ab4098f2838778ec558f2c39a6506a882fba9' ] || { echo 'R23 producer fingerprint mismatch' >&2; exit 3; }
mkdir -- "$2"; work=$(realpath "$2")
"$root/tools/assemble-native-source.sh" --check
"$producer" "$root/idiom/compiler.idiom" "$work/raw.c"
patch --batch --fuzz=0 --silent -o - "$work/raw.c" < "$root/bootstrap/compiler_profile.patch" > "$work/profile.c"
gcc -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O2 -I "$root/bootstrap/compiler_runtime" "-DIDIOM_BOOTSTRAP_C=\"$work/profile.c\"" "$root/bootstrap/adapter.c" -o "$work/idiom-gcc"
clang -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O0 -I "$root/bootstrap/compiler_runtime" "-DIDIOM_BOOTSTRAP_C=\"$work/profile.c\"" "$root/bootstrap/adapter.c" -o "$work/idiom-clang-O0"
"$work/idiom-gcc" "$root/idiom/compiler.idiom" "$work/self.c"
cmp "$work/raw.c" "$work/self.c"
(cd "$work"; sha256sum raw.c profile.c self.c idiom-gcc idiom-clang-O0 > SHA256SUMS)
