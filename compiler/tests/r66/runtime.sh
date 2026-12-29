#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for test in dial mailbox; do
    "${IDIOM_CC:-gcc}" -std=c99 -Wall -Wextra -Werror -pthread -Ibootstrap/user_runtime -O1 -fno-omit-frame-pointer -fsanitize=address,undefined -no-pie "tests/r66/$test.c" -o "$work/$test"
    UBSAN_OPTIONS=halt_on_error=1 timeout 15 "$work/$test"
done
