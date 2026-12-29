"""Extract verbatim production layout routines and transitive definitions for independent tests."""
import re, sys
from pathlib import Path
source=Path(__file__).resolve().parents[2]/'idiom/compiler.idiom'
s=source.read_text(); heads=list(re.finditer(r'^    (?:blueprint|routine) (\w+)\b',s,re.M)); blocks={m[1]:s[m.start():heads[i+1].start() if i+1<len(heads) else len(s)] for i,m in enumerate(heads)}
needed={'sg_inventory','scan_tree'}; prev=set()
while needed!=prev:
    prev=needed.copy()
    for k in prev: needed.update(set(re.findall(r'\b\w+\b',blocks[k]))&blocks.keys())
assert 'main' not in needed, needed
out='module ProductionGraphSlice contains\n'+''.join(blocks[k] for k in blocks if k in needed)+'\n    routine main of type action implements\n        show "slice"\n'
Path(sys.argv[1]).write_text(out)
print(f'{len(needed)} verbatim definitions; {len(out.encode())} bytes')
