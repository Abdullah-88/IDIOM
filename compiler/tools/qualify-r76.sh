#!/usr/bin/env bash
# Re-run local qualification on two extracted distributions. Run from a fresh copy.
set -euo pipefail
if [[ $# -lt 3 || $# -gt 4 ]]; then
    echo 'usage: qualify-r76.sh R75_ROOT R76_ROOT NEW_EVIDENCE_DIRECTORY [--without-leak-checks]' >&2
    exit 2
fi
prior=$(realpath "$1")
current=$(realpath "$2")
out=$(realpath -m "$3")
cd "$current/source"
(cd "$prior" && sha256sum --quiet -c SHA256SUMS)
(cd "$prior" && sha256sum --quiet -c -) <tests/r76/seeds.sha256
(cd "$current" && sha256sum --quiet -c SHA256SUMS)
sha256sum --quiet -c tests/r76/profile.sha256
tools/assemble-native-source.sh --check
mkdir "$out"
export PYTHONDONTWRITEBYTECODE=1 IDIOM_RUNTIME_DIR=$PWD/bootstrap/user_runtime IDIOM_STDLIB_DIR=$PWD/stdlib
export UBSAN_OPTIONS=halt_on_error=1
case "${4-}" in
    '') export ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 ;;
    --without-leak-checks) export ASAN_OPTIONS=detect_leaks=0:halt_on_error=1 ;;
    *) exit 2 ;;
esac
exec > >(tee "$out/results.log") 2>&1
echo "Local qualification with $ASAN_OPTIONS"
uname -sm
python3 tests/r76/differential.py "$out/resource.json" "$prior/bin/idiom" "$current/bin/idiom" "$current/bin/idiom-clang"
python3 tests/r69/depth.py "$current/bin/idiom-clang" "$out/shallow.json"
python3 tests/e6_r14_alias_composition/check.py "$current/bin/idiom-clang" "$out/alias"
PYTHONPATH=. python3 tests/e6_shared_resource_abi/check.py --compiler "$current/bin/idiom-clang" --output "$out/shared.json"
for cc in gcc clang; do
    export IDIOM_CC=$cc
    exe="$current/bin/idiom"
    if [[ $cc == clang ]]; then exe="$current/bin/idiom-clang"; fi
    "$exe" version --verbose
    "$exe" doctor
    for group in operations cancel join blocks recovery; do python3 "tests/$group/check.py" "$exe"; done
    tools/check-r70.sh "$exe"
    python3 tests/r72/check.py "$exe"
    for suite in r73 r74;do python3 "tests/$suite/check.py" "$exe" "$prior/bin/idiom";done
    python3 tests/r74/corpus.py "$exe"
    python3 tests/r75/parallel.py "$exe" "$prior/bin/idiom"
    for suite in check network providers;do python3 "tests/r75/$suite.py" "$exe";done
    python3 tests/r76/check.py "$exe"
    python3 tests/r76/diagnostics.py "$exe"
    python3 tests/r76/depth.py "$exe" "$out/deep-$cc.json"
    python3 tests/r76/network.py "$exe"
    python3 tests/r68/stress.py "$exe"
    python3 tests/r69/records_stress.py "$exe"
    bash tests/r65/extra.sh "$exe"
    "$cc" -std=c99 -pthread -Ibootstrap/user_runtime tests/r65/rollback.c bootstrap/user_runtime/idiom_shared_runtime.c -o "$out/rollback-$cc"
    "$out/rollback-$cc"
    for target in unwind process;do
        "$cc" -std=c99 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie -pthread -Ibootstrap/user_runtime -Istdlib/native "tests/r76/$target.c" -o "$out/$target-$cc"
        timeout 35 "$out/$target-$cc"
    done
done
python3 tools/check-canonical-syntax.py
python3 tests/operations/audit.py
echo "Completed local qualification with $ASAN_OPTIONS"
