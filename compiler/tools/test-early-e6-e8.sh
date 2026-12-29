#!/bin/sh
# Replays only the new tooling and independent native channel experiment.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$root"
[ "$#" -ge 1 ] && [ "$#" -le 2 ] || { echo 'Usage: tools/test-early-e6-e8.sh NEW_OUTPUT_DIRECTORY [--tsan]' >&2; exit 2; }
[ "$#" -eq 1 ] || [ "$2" = --tsan ] || exit 2
mkdir "$1"
out=$(realpath "$1")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
python -m idiom.early_e6_e8_screen --output "$out/screen.json"
for cc in gcc clang; do
    "$cc" -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O2 -I experiments/e6c tests/early_e6_e8/channel.c -o "$work/channel-$cc"
    timeout 30 "$work/channel-$cc" >"$out/channel-$cc.log"
    cat "$out/channel-$cc.log"
done
clang -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -I experiments/e6c tests/early_e6_e8/channel.c -o "$work/channel-san"
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 timeout 30 "$work/channel-san" >"$out/channel-san.log"
cat "$out/channel-san.log"
if [ "$#" -eq 2 ]; then
    gcc -std=c99 -pedantic-errors -Wall -Wextra -Werror -pthread -O1 -g -fsanitize=thread -I experiments/e6c tests/early_e6_e8/channel.c -o "$work/channel-tsan"
    TSAN_OPTIONS=halt_on_error=1 timeout 30 "$work/channel-tsan" >"$out/channel-tsan.log"
    cat "$out/channel-tsan.log"
fi
