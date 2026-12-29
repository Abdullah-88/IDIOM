#!/usr/bin/env python3
"""Named loans must not bypass existing partial-move and shared-loan admission."""
import json, os, subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent; R=here.parents[1]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]);O.mkdir(parents=True)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(R/'stdlib')}; rows=[]
base=(R/'tests/e6_n3/borrow_moved_bad.idiom').read_text();src=base.replace('borrow left from pair within','borrow left from pair as reader_loan within').replace('            show "bad"','            show value from reader_loan')
restored=src.replace('        borrow left','        set left from pair to build Leaf providing\n            value as 7\n        borrow left').replace('        show "bad"','        show "restored"')
shared=(here/'subfield.idiom').read_text().replace('exclusive pair_value as parent_loan guarding','borrow pair_value as parent_loan within').replace('            exclusive first_value from parent_loan as child_loan guarding\n                set child_loan to 8\n            verify first_value from parent_loan is 8\n            verify second_value from parent_loan is 2','            set first_value from parent_loan to 8')
for name,code,expected in [('moved-target',src,'E6B-OWN001'),('restored-target',restored,None),('shared-record-mutation',shared,'S0-B002')]:
 f=O/(name+'.idiom');f.write_text(code);out=O/(name+'.c')
 for mode in ([],['--ownership-required']):
  p=subprocess.run([str(C),'emit',*mode,str(f),str(out)],env=env,text=True,capture_output=True,timeout=120);ok=(p.returncode!=0 and expected in p.stdout+p.stderr and not out.exists()) if expected else (p.returncode==0 and out.exists())
  if ok and not expected:
   q=subprocess.run([str(C),'run',*mode,str(f)],env=env,text=True,capture_output=True,timeout=120);ok=q.returncode==0 and q.stdout=='7\nrestored\n';out.unlink()
  rows.append(dict(case=name,mode=mode,passed=ok,returncode=p.returncode,diagnostics=p.stdout+p.stderr));print(rows[-1],flush=True)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(x['passed'] for x in rows))
