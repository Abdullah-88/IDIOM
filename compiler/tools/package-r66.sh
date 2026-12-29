#!/bin/bash
# Use only with trusted bootstrap outputs. Emit a normalized Linux bundle.
set -euo pipefail
cd "$(dirname "$0")/.."
gcc_build=$(realpath "$1")
clang_build=$(realpath "$2")
out=$(realpath -m "$3")
test ! -e "$out"
for lane in "$gcc_build" "$clang_build";do
    (cd "$lane" && sha256sum -c SHA256SUMS)
    cmp "$lane/compiler.idiom" idiom/compiler.idiom
    cmp "$lane/compiler1" "$lane/compiler3"
    cmp "$lane/compiler2" "$lane/compiler3"
    for n in 1 2 3 4;do cmp "$gcc_build/generation1.c" "$lane/generation$n.c";done
done
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dir="$tmp/IDIOM_R66"
mkdir -p "$dir/bin" "$dir/share/idiom" "$dir/evidence"
cp "$gcc_build/compiler3" "$dir/bin/idiom"
cp "$clang_build/compiler3" "$dir/bin/idiom-clang"
cp "$gcc_build/SHA256SUMS" "$dir/evidence/gcc.sha256"
cp "$clang_build/SHA256SUMS" "$dir/evidence/clang.sha256"
cp -R bootstrap/user_runtime "$dir/share/idiom/runtime"
cp -R stdlib "$dir/share/idiom/stdlib"
cp README_R66.md "$dir/"
cp -R . "$dir/source"
find "$dir" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$dir" -type d -exec chmod 755 {} +
find "$dir" -type f -perm /111 -exec chmod 755 {} +
find "$dir" -type f ! -perm /111 -exec chmod 644 {} +
(cd "$dir" && find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS)
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -C "$tmp" -cf - IDIOM_R66 | gzip -n >"$tmp/bundle"
( set -C; cat "$tmp/bundle" >"$out" )
