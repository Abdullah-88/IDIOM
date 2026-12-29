#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: tools/test-e1-capacity-r4.sh NEW_OUTPUT_DIR' >&2; exit 2; }
out=$(realpath -m "$1"); mkdir "$out"; cd "$root"
for lane in gcc clang; do
  exe=build/native/idiom; [ "$lane" = gcc ] || exe=build/native/idiom-clang
  python tests/e1_capacity_r4/capacity.py "$exe" build/r3_verified/idiom "$out/capacity-$lane.json"
  python -m idiom.protocol_screen --build build/native --compiler "$lane" --output "$out/protocol-$lane.json"
  python -m idiom.e6b_completion_screen --compiler "$exe" --parent build/r3_verified/idiom --historical --gate --output "$out/parity-$lane.json"
done
python tests/e1_capacity_r4/partition_controls.py "$out/partition-controls.json"
python tests/e1_capacity_r4/grown_source.py "$out/grown"
python -m idiom.driver_screen --build build/native --output "$out/driver.json"
