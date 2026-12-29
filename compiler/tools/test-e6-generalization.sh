#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
PYTHONPATH=. python tests/e6_generalization/test_reference.py
