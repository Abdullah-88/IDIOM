#!/usr/bin/env bash
# Run in the R101 source tree with the extracted R100 package as seed.
set -euo pipefail
test "$#" = 2 || { echo 'usage: bootstrap-r101.sh R100_ROOT NEW_OUTPUT' >&2;exit 2; }
seed=$(realpath "$1")
out=$(realpath -m "$2")
cd "$(dirname "$0")/.."
(cd "$seed" && sha256sum -c --quiet SHA256SUMS)
(cd "$seed" && sha256sum -c --quiet -) <tests/r101/seeds.sha256
sha256sum -c --quiet tests/r101/profile.sha256
tools/assemble-native-source.sh --check
mkdir "$out"
export IDIOM_RUNTIME_DIR="$PWD/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$PWD/stdlib"
"$seed/bin/idiom-clang" emit idiom/compiler.idiom "$out/1.c"
"$seed/bin/idiom" emit idiom/compiler.idiom "$out/reference.c"
cmp "$out/reference.c" "$out/1.c"
for cc in gcc clang;do
    cp "$out/1.c" "$out/${cc}1.c"
    for n in 1 2 3; do
        patch --batch --silent --fuzz=0 -o - "$out/${cc}$n.c" <bootstrap/compiler_profile.patch >"$out/$cc.profile.c"
        "$cc" -std=c99 -O0 -pthread -I bootstrap/compiler_runtime "-DIDIOM_BOOTSTRAP_C=\"$out/$cc.profile.c\"" bootstrap/adapter.c -o "$out/$cc$n"
        cmp "$out/${cc}1" "$out/$cc$n"
        "$out/$cc$n" emit idiom/compiler.idiom "$out/$cc$((n+1)).c"
        cmp "$out/1.c" "$out/$cc$((n+1)).c"
    done
    sha256sum "$out/$cc"[1234].c "$out/$cc"[123]
done
