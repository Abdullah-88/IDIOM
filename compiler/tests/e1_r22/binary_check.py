#!/usr/bin/env python3
"""Prove that binary-interface stubs cannot confer purity on opaque objects."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('output',type=Path);a=p.parse_args();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
def run(*args):
 q=subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=90);return [q.returncode,q.stdout,q.stderr]
def check(name,ok,actual):
 rows.append(dict(case=name,passed=bool(ok),actual=actual));print(name,'PASS' if ok else 'FAIL',flush=True)
for lane,exe in [('baseline',a.parent.resolve()),('candidate',a.compiler.resolve())]:
 d=O/lane;d.mkdir();src=d/'src';src.mkdir();bundle=d/'bundle'
 (src/'Alpha.idiom').write_text('''module Alpha contains
    export noisy
    export clean
    routine noisy of type calculation taking n of type integer giving back integer implements
        show "side effect"
        give back n plus 1
    routine clean of type calculation taking n of type integer giving back integer implements
        give back n plus 2
''')
 head='module Probe contains\n    import noisy from Alpha as A\n    import clean from Alpha as A\n'; main='    routine main of type action implements\n'
 (src/'main.idiom').write_text(head+main+'        show noisy from A taking 4\n');q=run(exe,'interface-pack',src/'main.idiom',bundle);check(lane+' pack',q[0]==0,q)
 if q[0]:continue
 f=bundle/'main.idiom';f.write_text(head+main+'        show noisy from A taking 4\n');q=run(exe,'run','--interface-only',f);check(lane+' ordinary call',q[0]==0 and q[1]=='side effect\n5\n',q)
 tests={
  'direct':head+main+'        show interpolate "{noisy from A taking 4}"\n',
  'transitive':head+'    routine wrap of type calculation taking n of type integer giving back integer implements\n        give back noisy from A taking n\n'+main+'        show interpolate "{wrap taking 4}"\n',
  'unproven-pure':head+main+'        show interpolate "{clean from A taking 4}"\n',
 }
 for name,source in tests.items():
  f.write_text(source);q=run(exe,'run','--interface-only',f)
  if lane=='baseline':ok=q[0]==0 and q[1]==('6\n' if name=='unproven-pure' else 'side effect\n5\n')
  else:ok=q[0]==2 and not q[1] and 'S0-P004' in q[2]
  check(lane+' '+name,ok,q)
  if lane=='candidate':
   target=bundle/'rejected';q=run(exe,'build','--interface-only',f,'-o',target);check(lane+' '+name+' no publication',q[0]==2 and not target.exists(),q)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))
