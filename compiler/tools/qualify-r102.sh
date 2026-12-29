#!/usr/bin/env bash
# Run the R102 integration suites against an extracted distribution.
set -euo pipefail
test "$#" = 2 || { echo 'usage: qualify-r102.sh R102_ROOT NEW_OUTPUT' >&2;exit 2; }
root=$(realpath "$1")
out=$(realpath -m "$2")
cd "$root"
sha256sum --quiet -c SHA256SUMS
mkdir "$out"
export PYTHONDONTWRITEBYTECODE=1
export IDIOM_RUNTIME_DIR="$root/share/idiom/runtime"
export IDIOM_STDLIB_DIR="$root/share/idiom/stdlib"
cd source
sha256sum --quiet -c tests/r102/profile.sha256
tools/assemble-native-source.sh --check
bash tests/r102/run.sh
bash tests/r83/abi.sh
bash tests/r84/abi.sh
bash tests/r86/abi.sh
python3 -B tests/r87/platform.py
python3 -B tests/r88/platform.py
python3 -B tests/r89/platform.py
python3 -B tests/r90/platform.py
bash tests/r90/runtime.sh
bash tests/r91/wasm.sh
bash tests/r92/fault.sh
bash tests/r93/portable.sh
bash tests/r94/native32.sh
bash tests/r95/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r96/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r97/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r98/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r99/runtime.sh
bash tests/r100/abi.sh
bash tests/r101/loans.sh
bash tests/r101/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r101/provider.py "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r100/platform.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r96/failure.sh "$root/bin/idiom" "$root/bin/idiom-clang"
bash tests/r96/events.sh
bash tests/r89/runtime.sh
for cc in gcc clang;do
    export IDIOM_CC=$cc
    exe="$root/bin/idiom"
    if [ "$cc" = clang ];then exe="$exe-clang";fi
    "$exe" doctor
    python3 -B tests/r101/diagnostics.py "$exe"
    python3 -B tests/r101/mixed.py "$exe" "$cc"
    python3 -B tests/r101/check.py "$exe" "$cc"
    python3 -B tests/r102/check.py "$exe" "$cc"
    python3 -B tests/r101/workflow.py "$exe" "$cc"
    python3 -B tests/r101/workspace.py "$exe"
    python3 -B tests/r102/workspace.py "$exe"
    python3 -B tests/r100/check.py "$exe" "$cc"
    python3 -B tests/r100/versions.py "$exe"
    python3 -B tests/r100/mixed.py "$exe" "$cc"
    python3 -B tests/r100/diagnostics.py "$exe"
    python3 -B tests/r99/check.py "$exe" "$cc"
    for t in check race project;do python3 -B tests/r98/$t.py "$exe" "$cc";done
    for t in check project network diagnostics publication contention mutations;do python3 -B tests/r97/$t.py "$exe" "$cc";done
    for t in check project network diagnostics;do python3 -B tests/r96/$t.py "$exe" "$cc";done
    for t in check project network diagnostics;do python3 -B tests/r95/$t.py "$exe" "$cc";done
    for t in check diagnostics network contracts;do python3 -B tests/r94/$t.py "$exe" "$cc";done
    for t in check diagnostics network expressions;do python3 -B tests/r93/$t.py "$exe" "$cc";done
    for t in check diagnostics project step;do python3 -B tests/r92/$t.py "$exe";done
    python3 -B tests/r92/network.py "$exe" "$cc"
    for t in check diagnostics project step trees;do python3 -B tests/r91/$t.py "$exe";done
    python3 -B tests/r91/network.py "$exe" "$cc"
    for t in check diagnostics project step versions;do python3 -B tests/r90/$t.py "$exe";done
    python3 -B tests/r90/network.py "$exe" "$cc"
    for t in check diagnostics editor step versions;do python3 -B tests/r89/$t.py "$exe";done
    python3 -B tests/r89/network.py "$exe" "$cc"
    for t in check diagnostics admission cache editor step;do python3 -B tests/r88/$t.py "$exe";done
    for t in network mixed;do python3 -B tests/r88/$t.py "$exe" "$cc";done
    for t in check diagnostics editor step;do python3 -B tests/r87/$t.py "$exe";done
    python3 -B tests/r87/network.py "$exe" "$cc"
    python3 -B tests/r87/recovery.py "$exe" "$cc"
    python3 -B tests/r86/check.py "$exe"
    python3 -B tests/r86/limits.py "$exe"
    python3 -B tests/r86/network.py "$exe" "$cc"
    python3 -B tests/r86/diagnostics.py "$exe"
    python3 -B tests/r85/check.py "$exe"
    python3 -B tests/r85/diagnostics.py "$exe"
    python3 -B tests/r85/network.py "$exe" "$cc"
    python3 -B tests/r85/workflow.py "$exe"
    python3 -B tests/r84/check.py "$exe"
    python3 -B tests/r84/arms.py "$exe"
    python3 -B tests/r84/event.py "$exe" "$cc"
    python3 -B tests/r84/format.py "$exe"
    python3 -B tests/r83/check.py "$exe"
    python3 -B tests/r83/edges.py "$exe"
    python3 -B tests/r83/rollback.py "$exe"
    python3 -B tests/r83/stress.py "$exe" "$cc"
    python3 -B tests/r82/check.py "$exe"
    python3 -B tests/r82/boundaries.py "$exe"
    python3 -B tests/r82/recovery.py "$exe"
    python3 -B tests/r82/stress.py "$exe" "$cc"
    python3 -B tests/r81/check.py "$exe"
    python3 -B tests/r81/ownership.py "$exe"
    python3 -B tests/r82/diagnostics.py "$exe"
    python3 -B tests/r81/stress.py "$exe" "$cc"
    for test in check guards cache boundaries;do python3 -B "tests/r80/$test.py" "$exe";done
    python3 -B tests/r80/stream.py "$exe" "$cc"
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
python3 -B tests/r80/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r81/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r81/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r82/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r82/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
for t in matrix cross;do python3 -B tests/r83/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
for t in matrix cross;do python3 -B tests/r84/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
for t in matrix cross;do python3 -B tests/r85/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
for t in matrix cross;do python3 -B tests/r86/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
for t in matrix cross;do python3 -B tests/r87/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
python3 -B tests/r87/tree.py "$root/bin/idiom" "$root/bin/idiom-clang"
for t in matrix reduction;do python3 -B tests/r88/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
python3 -B tests/r89/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r89/freeze.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r90/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
for t in cross equality batch matrix;do python3 -B tests/r91/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
for t in cross matrix;do python3 -B tests/r92/$t.py "$root/bin/idiom" "$root/bin/idiom-clang";done
python3 -B tests/r93/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r93/matrix.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r94/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r94/relocate.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r97/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
python3 -B tests/r98/cross.py "$root/bin/idiom" "$root/bin/idiom-clang"
