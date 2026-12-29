#!/bin/sh
# Build from the pinned seed (or a specified trusted native IDIOM binary).
# No Python compiler or Python orchestrator. The existing C profile remains explicit.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || { echo 'Usage: tools/bootstrap-native.sh NEW_DIRECTORY [TRUSTED_NATIVE_COMPILER]' >&2; exit 2; }
dest=$1
seed=${2:-"$root/bootstrap/seed"}
case $seed in /*) ;; *) seed=$(realpath -- "$seed");; esac
parent=$(CDPATH= cd -- "$(dirname -- "$dest")" && pwd)
leaf=$(basename -- "$dest")
case $leaf in .|..|/) echo 'Invalid destination' >&2; exit 2;; esac
dest=$parent/$leaf
[ ! -e "$dest" ] && [ ! -L "$dest" ] || { echo 'Destination exists' >&2; exit 3; }
work=$(mktemp -d "$parent/.idiom-bootstrap-XXXXXX")
trap 'rm -rf -- "$work"' EXIT HUP INT TERM
# C include macro is passed as one argument, not shell input. Refuse problematic include spellings.
case $work in *\"*|*\\*) echo 'Unsupported path for C include macro' >&2; exit 3;; esac
producer=$seed
"$root/tools/assemble-native-source.sh" --check
"$root/tools/assemble-native-source.sh" > "$work/compiler.idiom"
cc=${IDIOM_CC:-gcc}
opt=${IDIOM_BOOTSTRAP_OPT:--O2}
case $opt in -O0|-O2) ;; *) echo "Unsupported bootstrap optimization" >&2; exit 2;; esac
# The original seed cannot read the enlarged final source. Rebuild the
# capacity-only transition using the original seed (not a binary-only seed).
# With an explicitly supplied trusted compiler, the caller opts to skip the
# transition and must supply a compiler with the enlarged capacity.
if [ "$#" -eq 1 ]; then
    "$producer" "$root/bootstrap/capacity-transition.idiom" "$work/capacity_transition.c"
    patch --batch --fuzz=0 --silent -o - "$work/capacity_transition.c" < "$root/bootstrap/compiler_profile.patch" > "$work/capacity_transition_profile.c"
    "$cc" -DIDIOM_CAPACITY_ONLY -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "$opt" -I "$root/bootstrap/compiler_runtime" "-DIDIOM_BOOTSTRAP_C=\"$work/capacity_transition_profile.c\"" "$root/bootstrap/adapter.c" -o "$work/capacity_transition"
    "$work/capacity_transition" "$root/bootstrap/capacity-transition.idiom" "$work/capacity_transition_self.c"
    cmp "$work/capacity_transition.c" "$work/capacity_transition_self.c"
    producer=$work/capacity_transition
    printf 'Capacity transition built and self-checked\n'
fi
for n in 1 2 3; do
    raw=$work/generation$n.c
    profile=$work/profile$n.c
    exe=$work/compiler$n
    "$producer" "$work/compiler.idiom" "$raw"
    if [ "$n" != 1 ]; then cmp "$work/generation1.c" "$raw"; fi
    patch --batch --fuzz=0 --silent -o - "$raw" < "$root/bootstrap/compiler_profile.patch" > "$profile"
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -Wno-unused-function -pthread "$opt" -I "$root/bootstrap/compiler_runtime" "-DIDIOM_BOOTSTRAP_C=\"$profile\"" "$root/bootstrap/adapter.c" -o "$exe"
    if [ "$n" != 1 ]; then cmp "$work/profile1.c" "$profile"; cmp "$work/compiler1" "$exe"; fi
    producer=$exe
    printf 'Generation %s built\n' "$n"
done
"$producer" "$work/compiler.idiom" "$work/generation4.c"
cmp "$work/generation1.c" "$work/generation4.c"
cp "$producer" "$work/idiom"
(cd "$work" && {
    sha256sum generation?.c profile?.c compiler? idiom compiler.idiom
    if [ -f capacity_transition ]; then sha256sum capacity_transition capacity_transition.c capacity_transition_profile.c capacity_transition_self.c; fi
} > SHA256SUMS)
# Linux GNU mv -T avoids interpreting a directory destination as a parent. No overwrite.
mv -T --no-clobber -- "$work" "$dest"
[ ! -e "$work" ] || { echo 'Destination appeared during publication' >&2; exit 3; }
trap - EXIT HUP INT TERM
printf 'Three rebuilt native generations and fourth C emission verified: %s\n' "$dest"
