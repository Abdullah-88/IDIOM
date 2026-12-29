#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python3 -B tests/r65/net_test.py "$1"
"${IDIOM_CC:-gcc}" -std=c99 -Wall -Werror -pthread -Ibootstrap/user_runtime tests/r65/dns.c -o "$work/dns"
timeout 15 "$work/dns"
echo 'PASS 50 local lookups and 50 cancellations'
