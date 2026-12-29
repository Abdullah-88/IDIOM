#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
rt=bootstrap/user_runtime
"${IDIOM_CC:-gcc}" -std=c99 -Wall -Wextra -Werror -Wno-unused-function -pthread -I"$rt" -O1 -fno-omit-frame-pointer -fsanitize=address,undefined -no-pie tests/r67/accept.c "$rt/idiom_shared_runtime.c" -o "$tmp/accept"
UBSAN_OPTIONS=halt_on_error=1 timeout 12 "$tmp/accept"
