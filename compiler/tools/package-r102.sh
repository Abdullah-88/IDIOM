#!/bin/bash
# Package the R102 tools and verify the compiler core pin.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$#" = 3 || { echo "usage: $0 GCC_COMPILER CLANG_COMPILER OUTPUT";exit 2; }
out=$(realpath -m "$3")
test ! -e "$out"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dir="$tmp/IDIOM_R102_OWNERSHIP"
mkdir -p "$dir/bin" "$dir/share/idiom"
cp "$1" "$dir/bin/idiom"
cp "$2" "$dir/bin/idiom-clang"
cp -R bootstrap/user_runtime "$dir/share/idiom/runtime"
cp -R stdlib "$dir/share/idiom/stdlib"
cp tools/r72.py "$dir/share/idiom/"
cp README_R102.md IDIOM_R102_REVIEW.csv "$dir/"
"$dir/bin/idiom" build examples/r71/table.idiom -o "$dir/share/idiom/table-json"
cp README_R101.md IDIOM_R101_REVIEW.csv "$dir/"
cp README_R100.md IDIOM_R100_REVIEW.csv "$dir/"
cp README_R99.md IDIOM_R99_REVIEW.csv "$dir/"
cp README_R98.md IDIOM_R98_REVIEW.csv "$dir/"
cp README_R97.md IDIOM_R97_REVIEW.csv "$dir/"
cp README_R96.md IDIOM_R96_REVIEW.csv "$dir/"
cp README_R95.md IDIOM_R95_REVIEW.csv "$dir/"
cp README_R94.md IDIOM_R94_REVIEW.csv "$dir/"
cp README_R93.md IDIOM_R93_REVIEW.csv "$dir/"
cp README_R92.md IDIOM_R92_REVIEW.csv "$dir/"
cp README_R91.md IDIOM_R91_REVIEW.csv "$dir/"
cp README_R90.md IDIOM_R90_REVIEW.csv "$dir/"
cp README_R89.md IDIOM_R89_REVIEW.csv "$dir/"
cp README_R88.md IDIOM_R88_REVIEW.csv "$dir/"
cp README_R87.md IDIOM_R87_REVIEW.csv "$dir/"
cp README_R86.md IDIOM_R86_REVIEW.csv "$dir/"
cp README_R85.md IDIOM_R85_REVIEW.csv "$dir/"
cp README_R84.md IDIOM_R84_REVIEW.csv "$dir/"
cp README_R83.md IDIOM_R83_REVIEW.csv "$dir/"
cp README_R82.md IDIOM_R82_REVIEW.csv "$dir/"
cp README_R81.md IDIOM_R81_REVIEW.csv "$dir/"
cp README_R80.md IDIOM_R80_REVIEW.csv "$dir/"
cp README_R79.md IDIOM_R79_REVIEW.csv "$dir/"
cp README_R78.md "$dir/"
cp README_R77.md "$dir/"
cp README_R76.md IDIOM_R76_REVIEW.csv "$dir/"
cp README_R75.md "$dir/"
cp README_R74.md "$dir/"
cp README_R73.md "$dir/"
cp README_R72.md "$dir/"
cp IDIOM_Syntax_R70.html README_R71.md IDIOM_R71_INTERNAL_114.csv "$dir/"
cp -R . "$dir/source"
tools/assemble-native-source.sh --check
sha256sum -c tests/r102/profile.sha256
for exe in "$dir/bin/idiom" "$dir/bin/idiom-clang";do
    "$exe" version --verbose | grep -F "$(sha256sum idiom/compiler.idiom | cut -d' ' -f1)"
    "$exe" doctor
done
find "$dir" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$dir" -type d -exec chmod 755 {} +
find "$dir" -type f -perm /111 -exec chmod 755 {} +
find "$dir" -type f ! -perm /111 -exec chmod 644 {} +
(cd "$dir" && find . -type f ! -path ./SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum >SHA256SUMS)
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -C "$tmp" -cf - IDIOM_R102_OWNERSHIP | gzip -n >"$tmp/bundle"
( set -C; cat "$tmp/bundle" >"$out" )
