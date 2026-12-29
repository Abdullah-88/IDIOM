#!/usr/bin/env python3
"""Two independent owners: validate both resources on every call exit."""
import itertools,json,os,sys,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
ops=list(itertools.product(range(2),('read','close','call')));cases=[x for x in itertools.product(ops,repeat=3) if any(o=='call' for _,o in x)]
rows=[]
for start in range(0,len(cases),24):
 batch=cases[start:start+24];lines=['module MultiReplay contains','    routine consume of type action taking f of type FileResource implements','        show read resource byte at f']
 for i,seq in enumerate(batch):
  lines += [f'    routine probe_{i} of type action implements','        attempt','            create firstFile of type FileResource set to read resource open at "/dev/zero"','            create secondFile of type FileResource set to read resource open at "/dev/zero"']
  for k,o in seq:lines.append('            '+{'read':'show read resource byte at ','close':'show read resource close at ','call':'perform consume taking '}[o]+('firstFile','secondFile')[k])
  lines+=['        recover taking failure of type FileResourceFailure then','            show 0']
 lines+=['    routine main of type action implements','        show 0'];src=O/f'batch-{start}.idiom';src.write_text('\n'.join(lines)+'\n');dst=src.with_suffix('.json');p=subprocess.run([str(C),'semantic','--resource-signatures',str(src),str(dst)],env=E,capture_output=True,timeout=120);assert p.returncode==0,(p.returncode,p.stderr)
 j=json.loads(dst.read_text());q=j['resource_cfg_probe'];assert 'rejection' not in q,q;names={r['routine']:r['name'] for r in j['routines']};by={names[r['routine']]:r for r in q['callers']}
 for i,seq in enumerate(batch):
  r=by[f'probe_{i}'];states=[2,2];valid=True;expected=[]
  for k,o in seq:
   if states[k]!=2:valid=False;break
   pre=states[:]
   if o!='read':states[k]=4
   if o=='call':expected.append((k,pre,states[:]))
  ok=r['verified']==valid
  if not valid:ok=ok and 'bindings' not in r
  else:
   bs=sorted(r['bindings'],key=lambda b:b['binding']);assert len(bs)==2;calls=sorted((c for c in j['calls'] if c['caller']==r['routine']),key=lambda c:c['call']);assert len(calls)==len(expected)
   for c,(k,pre,post) in zip(calls,expected):
    phase=next(p for p in q['call_phases'] if p['commit']==c['call']);ok=ok and c['arguments'][0]['source_binding']==bs[k]['binding']
    for n,b in enumerate(bs):
     actual={(e['kind'],e['exit_mask'],e['disposal']) for e in b['exit_edges'] if e['from'] in (phase['preflight'],phase['commit'])};want={('resource-precommit',pre[n],'live' if pre[n]==2 else 'none'),('resource-postcommit',post[n],'live' if post[n]==2 else 'none')};ok=ok and actual==want
  rows.append({'sequence':seq,'expected':valid,'verified':r['verified'],'passed':bool(ok)})
  if not ok:print('FAIL',seq,r,flush=True)
print(sum(r['passed'] for r in rows),'/',len(rows));(O/'multi-summary.json').write_text(json.dumps({'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows},indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
