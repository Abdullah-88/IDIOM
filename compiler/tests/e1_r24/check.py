#!/usr/bin/env python3
"""Native effect-summary/local-value mutation regression; never treats an opaque binary as pure."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('baseline',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
C=a.compiler.resolve();B=a.baseline.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];F=Path(__file__).parent
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*cmd,extra_env=None):
 q=subprocess.run(list(map(str,cmd)),env=dict(E,**(extra_env or {})),capture_output=True,text=True,timeout=90);return [q.returncode,q.stdout,q.stderr]
def check(n,ok,detail):
 rows.append(dict(case=n,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if ok else 'FAIL',flush=True)
positive={'local-list':'22\n','local-record':'changed\noriginal\n12\n','local-copy':'79\n4\n1\n'}
for n,want in positive.items():
 f=F/(n+'.idiom');c=O/(n+'.c');strict=O/(n+'-strict.c');old=O/(n+'-old.c')
 q=run(B,'emit',f,old);check(n+' R23 rejection',q[0]==2 and 'S0-P004' in q[2],q)
 q=run(C,'emit',f,c);check(n+' ordinary emit',q==[0,'',''],q)
 r=run(C,'emit','--ownership-required',f,strict);check(n+' strict parity',r==[0,'',''] and c.exists() and strict.read_bytes()==c.read_bytes(),r)
 if q[0]:continue
 for name,cc,flags in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  b=O/(n+'-'+name);q=run(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',b);check(n+' '+name+' build',q[0]==0,q)
  if not q[0]:
   q=run(b);check(n+' '+name+' run',q==[0,want,''],q)
for n in ['hidden-output','parameter-mutation','immutable-mutation','recursive-effect']:
 f=F/(n+'.idiom')
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,f,c);check(n+' '+mode+' rejected',q[0]==2 and q[1]=='' and 'S0-P004' in q[2] and c.read_text()=='KEEP\n',q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
