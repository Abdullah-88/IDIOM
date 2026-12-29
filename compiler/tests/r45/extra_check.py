#!/usr/bin/env python3
"""Structural string conversion and nested recovery regression."""
import json,os,random,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True);E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[];rng=random.Random(45002)
def run(*a):return subprocess.run(list(map(str,a)),env=E,capture_output=True,text=True,timeout=120)
def req(p):assert p.returncode==0,(p.args,p.stdout,p.stderr)
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=None if ok else detail))
 if not ok:print('FAIL',name,repr(detail)[:400],flush=True)
def quote(s):return '"'+''.join('\\u%04x'%ord(c) if ord(c)<32 else '\\'+c if c in '\\"' else c for c in s)+'"'
values=['','x','a"b','a\\b','😀','é','\t\n','\x01','a b','true','null','[1, 2]','{"a":2}'];cases=[]
for _ in range(40):cases.append(tuple(rng.choice(values) for _ in range(4)))
for n in [65515,65520,65522,65524,65534,65535]:cases.append(('a','b','a'*n,''))
for n in [10918,10920,10921]:cases.append(('a','b','\x01'*n,''))
for name in ('strings','nested_protected'):
 c=O/(name+'.c');b=O/(name+'-ordinary.c');src=R/'tests/r45'/f'{name}.idiom';req(run(C,'emit','--ownership-required',src,c));req(run(C,'emit',src,b));ck(name+' parity',c.read_bytes()==b.read_bytes())
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);req(run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
  if name=='strings':
   for i,(k,l,v,w) in enumerate(cases):
    want='{'+quote(k)+':'+quote(v)+','+quote(l)+':'+quote(w)+'}';want=(want if len(want.encode())<=65536 else 'absent')+'\n{}\nabsent\n';p=run(exe,k,l,v,w);ck(f'{name}-{cc}-{i}',(p.returncode,p.stdout,p.stderr)==(0,want,''),(p.returncode,p.stdout[:100],p.stderr[:100],want[:100]))
  else:
   p=run(exe);ck(name+' '+cc,(p.returncode,p.stdout,p.stderr)==(0,'5\n2\ninner\n8\n2\ninner\n6\n3\n7\n9\n',''),(p.returncode,p.stdout,p.stderr))
 if name=='nested_protected':
  bad=O/'immutable.idiom';bad.write_text(src.read_text().replace('create mutable number','create number'));out=O/'sentinel.c';out.write_text('sentinel');p=run(C,'emit','--ownership-required',bad,out);ck('nested immutable mutation rejected',p.returncode==2 and out.read_text()=='sentinel',p.stderr)
(O/'extra-summary.json').write_text(json.dumps(dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))
