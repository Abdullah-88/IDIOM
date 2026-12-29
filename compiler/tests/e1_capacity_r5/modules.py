#!/usr/bin/env python3
"""Check the enlarged total module-source budget, independent of token budget."""
import json,subprocess,sys,re
from pathlib import Path
exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir();rows=[]
src=out/'Start.idiom';dep=out/'Lib.idiom';dst=out/'program.c';base=b'module Start contains\n    import answer from Lib\n    routine main of type action implements\n        show answer taking 1\n';lib=b'module Lib contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 41\n';src.write_bytes(base);dep.write_bytes(lib)
def run():return subprocess.run([exe,'emit',src,dst],capture_output=True,timeout=180)
p=run();assert p.returncode==0,p.stderr;expected=dst.read_bytes()
def normalize(s):return re.sub(rb'/\* source line [0-9]+ \*/',b'/* source line */',s)
for n in (2097153,4194304,4194305):
 q,r=divmod(n-len(base)-len(lib),1024);dep.write_bytes(lib+(b'--'+b'x'*1021+b'\n')*q+(b'\n' if r==1 else b'--'+b'x'*(r-2) if r>=2 else b''));dst.write_bytes(b'KEEP\n');p=run();actual=dst.read_bytes();ok=(p.returncode==0 and not p.stderr and normalize(actual)==normalize(expected)) if n<=4194304 else (p.returncode==2 and p.stderr==b'IDIOM-S1|E3-LIM001|0|0\n' and actual==b'KEEP\n');rows.append({'bytes':n,'passed':ok,'exit':p.returncode,'stderr':p.stderr.decode()});print(rows[-1],flush=True)
(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(x['passed'] for x in rows)
