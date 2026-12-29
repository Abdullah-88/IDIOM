#!/usr/bin/env python3
"""Replay captured native CLI ELF symbol inventories, not just exit status."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('captured',type=Path);p.add_argument('report',type=Path);a=p.parse_args();rows=[]
for f in sorted(a.captured.glob('*-san/symbols.json')):
    sym=json.loads(f.read_text());defined={};needed=[]
    for name,body in sym.items():
        for line in body.splitlines():
            words=line.split()
            if len(words)<2 or not words[-1].startswith('idiom_e3n_'):continue
            if words[-2]=='T':defined.setdefault(words[-1],[]).append(name)
            elif words[-2]=='U':needed.append((name,words[-1]))
    ok=bool(needed) and all(len(v)==1 for v in defined.values()) and all(symbol in defined and defined[symbol][0]!=name for name,symbol in needed)
    rows.append(dict(fixture=f.parent.name,passed=ok,defined=defined,needed=needed));print(f.parent.name,ok,len(needed),flush=True)
a.report.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not rows or not all(r['passed'] for r in rows))
