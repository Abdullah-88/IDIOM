#!/bin/sh
# Optional detached signature for a verified development package manifest.
# Key ownership and release authorization remain the caller's responsibility.
set -eu
[ "$#" -eq 2 ] || { echo 'Usage: sign-package-manifest.sh PACKAGE_DIRECTORY SIGNING_FINGERPRINT' >&2; exit 2; }
key=$2
case "$key" in *[!0-9A-Fa-f]*|'') echo 'An explicit hexadecimal fingerprint is required' >&2; exit 2;; esac
[ "${#key}" -eq 40 ] || [ "${#key}" -eq 64 ] || { echo 'A full fingerprint is required' >&2; exit 2; }
cd -- "$1"
[ -f SHA256SUMS ] && [ ! -L SHA256SUMS ] && [ ! -e SHA256SUMS.asc ] && [ ! -L SHA256SUMS.asc ] || { echo 'Missing manifest or existing signature' >&2; exit 3; }
# Only relative, ordinary package files from this directory are admitted.
count=0; deb=0; tar=0
while IFS=' ' read -r hash name; do
    case "$hash" in *[!0-9a-f]*|'') exit 2;; esac
    [ "${#hash}" -eq 64 ] || exit 2
    case "$name" in */*|.*|*[!A-Za-z0-9_.~-]*) exit 2;; *.deb) deb=$((deb+1));; *.tar.gz) tar=$((tar+1));; *) exit 2;; esac
    [ -f "$name" ] && [ ! -L "$name" ] || exit 2
    count=$((count+1))
done < SHA256SUMS
[ "$count" -eq 2 ] && [ "$deb" -eq 1 ] && [ "$tar" -eq 1 ] || exit 2
sha256sum --strict -c SHA256SUMS
work=$(mktemp -d .idiom-sign-XXXXXX)
trap 'rm -rf -- "$work"' EXIT HUP INT TERM
cp -- SHA256SUMS "$work/manifest"
gpg --batch --no-tty --local-user "$key" --armor --detach-sign --output "$work/signature" "$work/manifest"
gpg --batch --verify "$work/signature" "$work/manifest"
cmp "$work/manifest" SHA256SUMS
sha256sum --strict -c SHA256SUMS
ln -- "$work/signature" SHA256SUMS.asc
printf 'Signed verified development manifest with caller-selected key; no release authorization implied.\n'
