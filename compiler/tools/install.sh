#!/bin/sh
# Install the sole native compiler and matching user runtime. No Python required.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
prefix=${1:-"$HOME/.local"}
[ "$#" -le 1 ] || { echo 'Usage: tools/install.sh [PREFIX]' >&2; exit 2; }
[ -x "$root/build/native/idiom" ] || { echo 'No native IDIOM binary; build first.' >&2; exit 3; }
mkdir -p "$prefix/bin" "$prefix/share/idiom/runtime" "$prefix/share/idiom/stdlib"
# Refuse to overwrite an existing install; explicit upgrade/removal is user-controlled.
for p in "$prefix/bin/idiom" "$prefix/bin/idiom-resource-link"; do
    if [ -e "$p" ] || [ -L "$p" ]; then echo "Refusing to overwrite $p" >&2; exit 3; fi
done
for kind in runtime stdlib; do
    dir="$root/stdlib"
    if [ "$kind" = runtime ]; then dir="$root/bootstrap/user_runtime"; fi
    for src in "$dir"/*.idiom "$dir"/idiom_*; do
        [ -f "$src" ] || continue
        p="$prefix/share/idiom/$kind/$(basename "$src")"
        if [ -e "$p" ] || [ -L "$p" ]; then echo "Refusing to overwrite $p" >&2; exit 3; fi
    done
done
install -m 0644 "$root"/bootstrap/user_runtime/idiom_* "$prefix/share/idiom/runtime/"
install -m 0644 "$root"/stdlib/*.idiom "$prefix/share/idiom/stdlib/"
install -m 0755 "$root/tools/resource-link.py" "$prefix/bin/idiom-resource-link"
install -m 0755 "$root/build/native/idiom" "$prefix/bin/idiom"
printf 'Installed IDIOM: %s/bin/idiom\nAdd %s/bin to PATH.\n' "$prefix" "$prefix"
