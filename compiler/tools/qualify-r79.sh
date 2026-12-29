#!/usr/bin/env bash
# Run the R79 integration suites against an extracted distribution.
set -euo pipefail
test "$#" = 2 || { echo 'usage: qualify-r79.sh R79_ROOT NEW_OUTPUT' >&2;exit 2; }
root=$(realpath "$1")
out=$(realpath -m "$2")
cd "$root"
sha256sum --quiet -c SHA256SUMS
mkdir "$out"
export PYTHONDONTWRITEBYTECODE=1
export IDIOM_RUNTIME_DIR="$root/share/idiom/runtime"
export IDIOM_STDLIB_DIR="$root/share/idiom/stdlib"
cd source
sha256sum --quiet -c tests/r79/profile.sha256
tools/assemble-native-source.sh --check
for cc in gcc clang;do
    export IDIOM_CC=$cc
    exe="$root/bin/idiom"
    if [ "$cc" = clang ];then exe="$exe-clang";fi
    "$exe" doctor
    for test in check modes forwarding;do
        python3 -B "tests/r79/$test.py" "$exe"
    done
    python3 -B tests/r79/recovery.py "$exe" "$cc"
    for test in check graphs origins;do
        python3 -B "tests/r78/$test.py" "$exe"
    done
    python3 -B tests/r78/sanitize.py "$exe" "$cc"
    python3 -B tests/r78/depth.py "$exe" "$out/$cc-depth.json"
    python3 -B tests/r74/corpus.py "$exe"
done
python3 -B tests/r79/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
