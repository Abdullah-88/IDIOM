#!/usr/bin/env python3
"""Deterministic contract serialization roundtrip and lexeme preservation fuzz."""
import json,random,os,sys,subprocess
from pathlib import Path
D=Path(sys.argv[1]);rng=random.Random(47006);rows=[]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def value(depth):
 scalar=[None,False,True,rng.randrange(-2**63,2**63),rng.choice(['é😀','a\nb','"\\','', 'x\t y'])]
 if depth and rng.randrange(2):
  return [value(depth-1) for _ in range(rng.randrange(4))] if rng.randrange(2) else {str(i):value(depth-1) for i in range(rng.randrange(4))}
 return rng.choice(scalar)
for i in range(128):
 s=''.join(rng.choice('abc \t\n\r"\\é😀\x01\x1f') for _ in range(rng.randrange(40)))
 v=value(4);raw=json.dumps(v,ensure_ascii=False,indent=2);compact=json.dumps(v,ensure_ascii=False,separators=(',',':'))
 # Only whitespace outside the raw string lexemes may change.
 for cc in ('gcc','clang'):
  p=subprocess.run([str(D/cc),s,raw],env=env,capture_output=True,text=True,timeout=10);ok=False
  if p.returncode==0 and not p.stderr:
   try:
    lines=p.stdout.splitlines();ok=len(lines)==9 and json.loads(lines[1])==s and lines[2]==compact and lines[4]=='['+compact+',null]' and lines[5]=='{"x":'+compact+',"x":null}'
   except (ValueError,IndexError):pass
  rows.append({'case':i,'backend':cc,'passed':ok})
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};Path(sys.argv[2]).write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
