#!/usr/bin/env python3
"""Snapshot re-entry and checked exception edges; native compilation only."""
import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=Path(__file__).parent;sys.path.insert(0,str(R))
from idiom.operation_ownership_diff import compare
from idiom.e6b_completion_screen import validate_graph
C=Path(sys.argv[1]).resolve();P=Path(sys.argv[2]).resolve();O=Path(sys.argv[3]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=E,cwd=O,timeout=120);return q.returncode,q.stdout,q.stderr
def ck(name,ok,detail):
 rows.append(dict(case=name,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,ok,flush=True)
for n,want in [('reentry','7\n7\n8\n3\n'),('exception','1\n2\n2\n')]:
 src=F/(n+'.idiom');c=O/(n+'.c');old=O/(n+'-old.c');report=O/(n+'.json');strict=O/(n+'-strict.c')
 q=run(P,'check','--ownership-required',src);ck(n+' R24 strict rejection',q[0]==2 and 'E6B-ADM001' in q[2],q)
 q=run(P,'emit',src,old);ck(n+' R24 ordinary',q[0]==0,q)
 q=run(C,'emit',src,c);ck(n+' ordinary',q[0]==0,q)
 q=run(C,'emit','--ownership-required',src,strict);ck(n+' strict parity',q[0]==0 and strict.read_bytes()==old.read_bytes()==c.read_bytes(),q)
 q=run(C,'semantic','--ownership-required',src,report);ck(n+' semantic report',q[0]==0,q)
 if q[0]==0:
  try:
   j=json.loads(report.read_text());v=validate_graph(j);r=compare(j);(O/(n+'-replay.json')).write_text(json.dumps(r,indent=2));ck(n+' independent replay',r['native_states_matched'] and not r['violations'] and (n!='exception' or v['exception_edges']>0),{'graph':v,'comparisons':r['state_comparisons']})
  except Exception as exc:ck(n+' independent replay',False,repr(exc))
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(n+'-'+cc);q=run(cc,'-std=c99','-pedantic-errors','-pthread','-I',R/'bootstrap/user_runtime',*flags,strict,'-o',exe);ck(n+' '+cc+' compile',q[0]==0,q)
  if q[0]==0:q=run(exe);ck(n+' '+cc+' runtime',q==(0,want,''),q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
