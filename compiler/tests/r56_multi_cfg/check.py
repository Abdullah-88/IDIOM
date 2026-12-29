#!/usr/bin/env python3
"""Diagnostic-only multi-resource call profile: cross-check canonical identities,
shared precommit/postcommit origins, exact live/consumed states and rejection.
Pass --native to require integrated executable admission."""
import json, os, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; exe=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
native="--native" in sys.argv[3:]
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'));rows=[]
def run(*args):return subprocess.run([str(exe),*map(str,args)],env=env,capture_output=True,timeout=120)
def source(n):
 s='module Probe contains\n    routine consume of type action taking '+' and '.join(f'f{i} of type FileResource' for i in range(n))+' implements\n'
 for i in range(n):s+=f'        show read resource byte at f{i}\n'
 for i in range(n):s+=f'        show read resource close at f{i}\n'
 s+='    routine main of type action implements\n        attempt\n'
 for i in range(n):s+=f'            create owner{i} of type FileResource set to read resource open at "/dev/zero"\n'
 s+='            perform consume taking '+' and '.join(f'owner{i}' for i in reversed(range(n)))+'\n        recover taking failure of type FileResourceFailure then\n            show "caught"\n        show "done"\n';return s
cases=[(f'owners-{n}',source(n),n) for n in (2,3,4,8)]
s=source(2);cases.extend([('duplicate',s.replace('taking owner1 and owner0','taking owner0 and owner0'),0),('after-call',s.replace('taking owner1 and owner0\n','taking owner1 and owner0\n            show read resource byte at owner0\n'),0),('before-call-close',s.replace('            perform consume','            show read resource close at owner0\n            perform consume'),0),('callee-after-close',s.replace('        show read resource byte at f0','        show read resource close at f0\n        show read resource byte at f0'),0),('wrong-type',s.replace('taking owner1 and owner0','taking owner1 and 42'),0),('nine',source(9),0)])
for name,s,n in cases:
 try:
  p=out/(name+'.idiom');p.write_text(s);r=out/(name+'.json');r.write_text('sentinel');z=run('semantic','--resource-cfg-check',p,r)
  if n:
   assert z.returncode==0,(z.stdout,z.stderr);j=json.loads(r.read_text());assert j['post_type_checked'] and j['executable_admission']==native;q=j['cfg'];assert len(q['parameters'])==n and len(q['callers'])==1 and len(q['call_phases'])==1;assert all(x['verified'] for x in q['parameters']+q['callers']);phase=q['call_phases'][0];bindings=q['callers'][0]['bindings'];assert len(bindings)==n
   for b in bindings:
    es=b['exit_edges'];assert any(e['from']==phase['preflight'] and e['kind']=='resource-precommit' and e['exit_mask']==2 for e in es),b;assert any(e['from']==phase['commit'] and e['kind']=='resource-postcommit' and e['exit_mask']==4 for e in es),b
   assert len({b['binding'] for b in bindings})==n
  else:assert z.returncode==2 and r.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  d=out/(name+'.c');d.write_text('sentinel');z=run('emit','--ownership-required',p,d)
  if n and native:assert z.returncode==0 and 'idiom_rabi_enter_planned_files_staged' in d.read_text(),(z.returncode,z.stdout,z.stderr)
  else:assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  rows.append(dict(case=name,passed=True,owners=n));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
