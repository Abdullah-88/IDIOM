#!/bin/sh
# Reproducible Linux x86-64 development preview distribution. Not a signed
# production release. Build from the exact tested native compiler.
set -eu
[ "$#" -eq 2 ] || { echo 'Usage: tools/package-linux.sh NATIVE_COMPILER NEW_DIRECTORY' >&2; exit 2; }
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
exe=$(realpath -- "$1"); dest=$2
parent=$(CDPATH= cd -- "$(dirname -- "$dest")" && pwd); leaf=$(basename -- "$dest")
case "$leaf" in .|..|/) exit 2;; esac
dest=$parent/$leaf
[ ! -e "$dest" ] && [ ! -L "$dest" ] || { echo 'Destination already exists' >&2; exit 3; }
[ -x "$exe" ] && [ "$("$exe" version)" = 'IDIOM 1.0-dev R61-resource-ir-preview' ] || { echo 'Wrong compiler checkpoint' >&2; exit 3; }
[ "$(uname -m)" = x86_64 ] && readelf -h "$exe" | grep -q 'Advanced Micro Devices X86-64' || { echo 'Linux x86-64 compiler required' >&2; exit 3; }
core=$(sha256sum "$root/idiom/compiler.idiom" | cut -d' ' -f1)
"$exe" version --verbose | grep -Fx "core-source-sha256: $core" >/dev/null
# Reject compiler/runtime combinations that fail their own pinned smoke check.
IDIOM_RUNTIME_DIR="$root/bootstrap/user_runtime" IDIOM_STDLIB_DIR="$root/stdlib" IDIOM_CC=gcc "$exe" doctor >&2
# The minimum glibc version is derived from actual dynamic symbols.
glibc=$(readelf --version-info "$exe" | grep -o 'GLIBC_[0-9][0-9.]*' | sed 's/GLIBC_//' | sort -Vu | tail -1)
[ -n "$glibc" ] || { echo 'Cannot identify glibc ABI' >&2; exit 3; }
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1797120000} LC_ALL=C TZ=UTC
case "$SOURCE_DATE_EPOCH" in ''|*[!0-9]*) exit 2;; esac
work=$(mktemp -d "$parent/.idiom-package-XXXXXX")
trap 'rm -rf -- "$work"' EXIT HUP INT TERM
payload=$work/payload; out=$work/out; mkdir -p "$out" "$payload/bin" "$payload/share/idiom/runtime" "$payload/share/idiom/stdlib" "$payload/share/idiom/editor-python/idiom" "$payload/share/doc/idiom-native"
install -m 0755 "$root/tools/resource-link.py" "$payload/bin/idiom-resource-link"
install -m 0755 "$exe" "$payload/bin/idiom"
for name in idiom_stage0_runtime.h idiom_resource_abi.h idiom_resource_abi_impl.h idiom_shared_runtime.h idiom_shared_runtime.c idiom_blocking_int_channel.h idiom_tcp_stream.h idiom_socket_owner.h idiom_network.h; do
    install -m 0644 "$root/bootstrap/user_runtime/$name" "$payload/share/idiom/runtime/$name"
done
for name in "$root"/stdlib/*.idiom; do install -m 0644 "$name" "$payload/share/idiom/stdlib/"; done
for name in __init__.py __main__.py editor_server.py editor_navigation.py editor_overlay.py interface_diff.py interface_invalidation.py json_derive.py; do install -m 0644 "$root/idiom/$name" "$payload/share/idiom/editor-python/idiom/"; done
install -m 0644 "$root/editor/idiom.tmLanguage.json" "$payload/share/idiom/"
cat > "$payload/bin/idiom-lsp" <<'EOF'
#!/bin/sh
# Optional Python editor transport; the native compiler supplies semantic data.
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHONNOUSERSITE=1 PYTHONPATH="$prefix/share/idiom/editor-python" exec python3 -m idiom.editor_server --native-executable "$prefix/bin/idiom" "$@"
EOF
chmod 0755 "$payload/bin/idiom-lsp"
cat > "$payload/bin/idiom-interface-diff" <<'EOF'
#!/bin/sh
# Optional typed-source comparison; not binary ABI certification.
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHONNOUSERSITE=1 PYTHONPATH="$prefix/share/idiom/editor-python" exec python3 -m idiom.interface_diff "$@"
EOF
chmod 0755 "$payload/bin/idiom-interface-diff"
cat > "$payload/bin/idiom-interface-invalidation" <<'LAUNCHER'
#!/bin/sh
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHONNOUSERSITE=1 PYTHONPATH="$prefix/share/idiom/editor-python" exec python3 -m idiom.interface_invalidation "$@"
LAUNCHER
chmod 0755 "$payload/bin/idiom-interface-invalidation"
cat > "$payload/bin/idiom-json-derive" <<'LAUNCHER'
#!/bin/sh
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHONNOUSERSITE=1 PYTHONPATH="$prefix/share/idiom/editor-python" exec python3 -m idiom.json_derive "$@"
LAUNCHER
chmod 0755 "$payload/bin/idiom-json-derive"
mkdir -p "$payload/share/doc/idiom-native/examples"
for name in "$root"/examples/r44/*; do install -m 0644 "$name" "$payload/share/doc/idiom-native/examples/"; done
mkdir -p "$payload/share/doc/idiom-native/examples/r45"
for name in "$root"/examples/r45/*; do install -m 0644 "$name" "$payload/share/doc/idiom-native/examples/r45/"; done
install -m 0644 "$root/docs/R61_IMPLEMENTATION.md" "$payload/share/doc/idiom-native/README.md"
install -m 0644 "$root/docs/R53_STDLIB_REFERENCE.md" "$payload/share/doc/idiom-native/R53_STDLIB_REFERENCE.md"
install -m 0644 "$root/docs/R47_API_EXAMPLES.md" "$payload/share/doc/idiom-native/R47_API_EXAMPLES.md"
mkdir -p "$payload/share/doc/idiom-native/examples/r47"
for name in "$root"/examples/r47/*; do install -m 0644 "$name" "$payload/share/doc/idiom-native/examples/r47/"; done
install -m 0755 "$root/tools/generate-stdlib-reference.py" "$payload/share/doc/idiom-native/generate-stdlib-reference.py"
install -m 0755 "$root/tools/verify-bootstrap-chain.py" "$payload/share/doc/idiom-native/verify-bootstrap-chain.py"
install -m 0755 "$root/tools/verify-linux-release.py" "$payload/share/doc/idiom-native/verify-linux-release.py"
install -m 0644 "$root/docs/R45_API_EXAMPLES.md" "$payload/share/doc/idiom-native/R45_API_EXAMPLES.md"
install -m 0755 "$root/tools/generate-api-examples.py" "$payload/share/doc/idiom-native/generate-api-examples.py"
"$exe" version --verbose > "$payload/share/doc/idiom-native/BUILD-METADATA.txt"
# Source/runtime provenance is distinct from the installed payload manifest.
install -m 0644 "$root/idiom/PINS.json" "$payload/share/doc/idiom-native/SOURCE-PINS.json"
(cd "$root"; sha256sum idiom/compiler.idiom bootstrap/adapter.c bootstrap/r61.h bootstrap/r61_link.h tools/resource-link.py bootstrap/developer.h bootstrap/separate_runtime_pins.h bootstrap/user_runtime/idiom_* stdlib/*.idiom idiom/__init__.py idiom/__main__.py idiom/json_derive.py idiom/editor_server.py idiom/editor_navigation.py idiom/editor_overlay.py idiom/interface_diff.py idiom/interface_invalidation.py editor/idiom.tmLanguage.json docs/R44_IMPLEMENTATION.md docs/R45_IMPLEMENTATION.md docs/R45_API_EXAMPLES.md docs/R46_IMPLEMENTATION.md docs/R46_STDLIB_REFERENCE.md docs/R47_IMPLEMENTATION.md docs/R53_STDLIB_REFERENCE.md docs/R47_API_EXAMPLES.md docs/R61_IMPLEMENTATION.md docs/R48_IMPLEMENTATION.md examples/r44/* examples/r45/* examples/r47/* tools/generate-api-examples.py tools/generate-stdlib-reference.py tools/verify-linux-release.py tools/verify-bootstrap-chain.py tools/package-linux.sh > "$payload/share/doc/idiom-native/INPUT-SHA256SUMS")
printf 'Required: Linux x86-64, glibc >= %s, GCC or Clang, libc development headers and binutils. Signed purity contract verification requires OpenSSL. Optional editor transport: Python 3.10+. Development preview; not a signed or authorized 1.0 release.\n' "$glibc" > "$payload/share/doc/idiom-native/REQUIREMENTS.txt"
(cd "$payload"; find bin share -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > share/doc/idiom-native/SHA256SUMS)
# Normalize ownership and timestamps; no absolute path entries or symlinks.
find "$payload" -type d -exec chmod 00755 {} +
find "$payload" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
(cd "$payload"; tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner -cf - bin share | gzip -n -9 > "$out/idiom-r61-linux-x86_64.tar.gz")
mkdir -p "$work/deb/DEBIAN" "$work/deb/usr"
cp -a "$payload/bin" "$payload/share" "$work/deb/usr/"
cat > "$work/deb/DEBIAN/control" <<EOF
Package: idiom-native
Version: 1.0~dev.r61.20261216
Architecture: amd64
Maintainer: IDIOM development distribution
Section: devel
Priority: optional
Depends: libc6 (>= $glibc), gcc, binutils, libc6-dev
Recommends: openssl
Suggests: python3 (>= 3.10)
Description: IDIOM R61 typed ownership and structured tasks preview
 Self-hosted IDIOM compiler, C99 runtime, standard library and CLI tools.
 Optional Python editor transport uses the native semantic compiler.
 This is an unsigned development checkpoint, not a production 1.0 release.
EOF
find "$work/deb" -type d -exec chmod 00755 {} +
find "$work/deb" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
dpkg-deb --root-owner-group --uniform-compression -Zgzip -z9 --build "$work/deb" "$out/idiom-native_1.0~dev.r61.20261216_amd64.deb"
(cd "$out"; sha256sum -- *.tar.gz *.deb > SHA256SUMS)
mv -T --no-clobber -- "$out" "$dest"
[ ! -e "$out" ] || { echo 'Destination appeared during publication' >&2; exit 3; }
printf 'Created reproducible development packages: %s\n' "$dest"
