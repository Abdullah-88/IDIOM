#!/usr/bin/env python3
"""Verify exact C99 identity between monolithic and native module projection."""
import argparse
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('monolithic',type=Path);p.add_argument('projection',type=Path);a=p.parse_args()
if a.monolithic.read_bytes()!=a.projection.read_bytes():raise SystemExit('Compiler C99 differs')
print('Native module emission byte-identical without local-name normalization')
