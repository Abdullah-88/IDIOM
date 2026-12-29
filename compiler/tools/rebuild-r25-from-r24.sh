#!/bin/sh
# Reproduce the R25 development candidate from the verified R24 producer.
set -eu
[ "$#" -eq 2 ] || { echo 'Usage: rebuild-r25-from-r24.sh R24_COMPILER NEW_DIRECTORY' >&2; exit 2; }
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
producer=$(realpath "$1")
[ -x "$producer" ] || exit 2
mkdir -- "$2"; work=$(realpath "$2")
"$root/tools/assemble-native-source.sh" --check
"$producer" "$root/idiom/compiler.idiom" "$work/raw.c"
patch --batch --fuzz=0 --silent -o - "$work/raw.c" < "$root/bootstrap/compiler_profile.patch" > "$work/profile.c"
for cc in gcc clang; do
 "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread -O0 -I "$root/bootstrap/compiler_runtime" "-DIDIOM_BOOTSTRAP_C=\"$work/profile.c\"" "$root/bootstrap/adapter.c" -o "$work/idiom-$cc"
done
"$work/idiom-gcc" "$root/idiom/compiler.idiom" "$work/self.c"
cmp "$work/raw.c" "$work/self.c"
(cd "$work"; sha256sum raw.c profile.c self.c idiom-gcc idiom-clang > SHA256SUMS)
