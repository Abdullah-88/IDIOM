#!/usr/bin/env python3
"""Inventory literal diagnostic identifiers in active native core/platform sources.
An inventory is not a semantic completeness proof; dynamic diagnostics may be absent.
"""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sources=[root/'idiom/compiler.idiom',*sorted((root/'bootstrap').glob('*.c')),*sorted((root/'bootstrap').glob('*.h'))]
pattern=re.compile(r'\b(?:S0|S1|E[1-8][A-Z]?)-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*\b')
rows={}
for p in sources:
 for n,l in enumerate(p.read_text().splitlines(),1):
  for m in pattern.finditer(l):
   code=m.group()
   if code.startswith(('S0-','S1-','E1-')):
    rows.setdefault(code,[]).append({'source':str(p.relative_to(root)),'line':n})
print(json.dumps({'scope':'literal S0/S1/E1 identifiers, including non-diagnostic labels; not exhaustive semantic catalogue','count':len(rows),'identifiers':dict(sorted(rows.items()))},indent=2))
