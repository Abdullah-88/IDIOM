#!/usr/bin/env python3
"""Exercise dynamic ownership boundaries, including preserved output."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'));rows=[]
def run(*args):
 r=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=60);return [r.returncode,r.stdout,r.stderr]
def check(name,ok,obs):rows.append(dict(case=name,passed=bool(ok),observed=obs));print(name,ok,flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);dest=w/'keep.c';src=w/'many.idiom';src.write_text('module Many contains\n    routine main of type action implements\n'+''.join(f'        create v{i} of type integer set to 1\n' for i in range(65))+'        show 1\n')
 for name,f,code in [('unsupported-operation',root/'tests/e6b_cells/multi_handler.idiom','E6B-ADM001'),('routine-budget',src,'E6B-ADM002')]:
  dest.write_text('KEEP\n');q=run(exe,'emit','--ownership-required',f,dest);check(name,q==[2,'',f'IDIOM-S1|{code}|0|0\n'] and dest.read_text()=='KEEP\n',q)
 src.write_text('module Simple contains\n    routine main of type action implements\n        show 1\n');q=run(exe,'run','--ownership-required',src);check('ADM003 not exposed as a diagnostic',q==[0,'1\n',''],q)
 # Reproduce the historical extended-report bound independently of its harness.
 for count in (129,256,257):
  src.write_text('module Many contains\n    routine main of type action implements\n'+''.join(f'        create v{i} of type integer set to 1\n' for i in range(count))+'        show 1\n');report=w/'bounded.json';report.write_text('KEEP\n');q=run(exe,'semantic','--expressions',src,report)
  # Record actual behavior, no new golden expectation chosen here.
  rows.append(dict(case=f'historical report bound {count}',passed=None,observed=q,output_preserved=report.read_text()=='KEEP\n'))
out.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(any(x['passed'] is False for x in rows))
