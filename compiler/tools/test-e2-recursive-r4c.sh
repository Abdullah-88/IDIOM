#!/bin/sh
# Keep raw historic expectations; separately validate only the intentional changes.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ "$#" -eq 1 ] || { echo 'Usage: tools/test-e2-recursive-r4c.sh NEW_OUTPUT_DIR' >&2; exit 2; }
out=$(realpath -m "$1"); mkdir "$out"; cd "$root"
parent="$root/build/r4b_verified/idiom"
for lane in gcc clang; do
    case $lane in gcc) exe="$root/build/native/idiom";; clang) exe="$root/build/native/idiom-clang";; esac
    python -m idiom.e2_recursive_r4c_screen "$exe" "$parent" "$out/focused-$lane.json"
    for suite in graph_matrix depth_matrix json_oracle interoperability; do
        python "tests/e2_recursive_r4c/$suite.py" "$exe" "$out/$suite-$lane.json"
    done
    python -m idiom.e6b_completion_screen --compiler "$exe" --parent "$parent" --historical --gate --output "$out/parity-$lane.json"
    for suite in e2_recursive_native e2_recursive_r2 e2_optional; do
        status=0; python -m "idiom.${suite}_screen" "$exe" "$out/$suite-$lane.json" || status=$?
        [ "$status" -eq 1 ] || exit 1
    done
    status=0; python -m idiom.e2_recursive_r4b_screen "$exe" "$root/build/r4a_verified/idiom" "$out/r4b-$lane.json" || status=$?
    [ "$status" -eq 1 ] || exit 1
    python tests/e2_recursive_r4c/compatibility_check.py "$exe" "$out" "$lane" "$out/compat-$lane.json"
    mkdir "$out/inherited-$lane"
    for suite in e1 e1b e2 e3 e3b e3c e3d e3d_separate e4a e4b e4c e4d e5b e5d e5e e6a e6b; do
        status=0; python -m "idiom.${suite}_screen" --compiler "$exe" --output "$out/inherited-$lane/$suite.json" || status=$?
        if [ "$suite" = e2 ]; then
            [ "$status" -eq 1 ] || exit 1
            python - "$out/inherited-$lane/e2.json" <<'PY'
import sys,json
bad=[r for r in json.load(open(sys.argv[1])) if not r['pass']]
assert len(bad)==1 and bad[0]['case']=='recursive_layout rejection' and bad[0]['observed'][:3]==[0,'',False]
PY
        else [ "$status" -eq 0 ] || exit 1; fi
    done
    python -m idiom.protocol_screen --build build/native --compiler "$lane" --output "$out/protocol-$lane.json"
done
python -m idiom.diagnostic_screen --build build/native --output "$out/diagnostics.json"
python -m idiom.language_screen --compiler build/native/idiom-clang --output "$out/language.json"
python - "$out/language.json" <<'PY'
import sys,json
assert json.load(open(sys.argv[1]))==json.load(open('evidence/e2_recursive_r4b/language.json'))
PY
