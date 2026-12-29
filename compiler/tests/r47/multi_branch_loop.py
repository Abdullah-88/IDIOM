#!/usr/bin/env python3
"""Independent two-owner path enumeration of branch + loop + exceptional call edges.
Monotone live->consumed states need at most two repetitions to witness invalidity.
This checks diagnostic evidence, not execution of resource-bearing signatures.
"""
import itertools,json,os,sys,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
# branch operations affect either owner, loop either reads or consumes one,
# final call always consumes the first or second owner.
choices=[(0,'read'),(1,'read'),(0,'close'),(1,'close'),(0,'call'),(1,'call'),(0,'none')]
cases=list(itertools.product(choices,choices,[(0,'read'),(1,'read'),(0,'close'),(1,'close'),(0,'call'),(1,'call'),(0,'none')],[(0,'call'),(1,'call')]))
# deterministic stratification; keep native projection batches bounded.
cases=cases[::7];rows=[]
def stmt(op):
 k,o=op;return 'show 0' if o=='none' else {'read':'show read resource byte at ','close':'show read resource close at ','call':'perform consume taking '}[o]+('firstFile','secondFile')[k]
def oracle(seq):
 masks={};valid=True
 for branch in (0,1):
  for iterations in range(3):
   st=[2,2]
   for pos in [branch]+[2]*iterations+[3]:
    k,o=seq[pos]
    if o=='none':continue
    if st[k]!=2:valid=False;break
    pre=st[:]
    if o!='read':st[k]=4
    if o=='call':
     m=masks.setdefault(pos,[[0,0],[0,0]])
     for n in range(2):m[0][n]|=pre[n];m[1][n]|=st[n]
 return valid,masks
def dispose(m):return 'live' if m==2 else 'conditional' if m in (3,6,7) else 'none'
for start in range(0,len(cases),16):
 batch=cases[start:start+16];lines=['module MultiBranchLoop contains','    routine consume of type action taking f of type FileResource implements','        show read resource byte at f']
 for i,(a,b,c,d) in enumerate(batch):
  lines += [f'    routine probe_{i} of type action implements','        attempt','            create firstFile of type FileResource set to read resource open at "/dev/zero"','            create secondFile of type FileResource set to read resource open at "/dev/zero"','            if true then','                '+stmt(a),'            otherwise','                '+stmt(b),'            while false loop','                '+stmt(c),'            '+stmt(d),'        recover taking failure of type FileResourceFailure then','            show 0']
 lines+=['    routine main of type action implements','        show 0'];src=O/f'batch-{start}.idiom';src.write_text('\n'.join(lines)+'\n');dst=src.with_suffix('.json');p=subprocess.run([str(C),'semantic','--resource-signatures',str(src),str(dst)],env=E,capture_output=True,timeout=90);assert p.returncode==0,p.stderr
 j=json.loads(dst.read_text());q=j['resource_cfg_probe'];assert 'rejection' not in q,q;names={r['routine']:r['name'] for r in j['routines']};by={names[r['routine']]:r for r in q['callers']}
 for i,seq in enumerate(batch):
  valid,masks=oracle(seq);r=by[f'probe_{i}'];ok=r['verified']==valid
  if not valid:ok=ok and 'bindings' not in r
  else:
   bs=sorted(r['bindings'],key=lambda b:b['binding']);calls=sorted((c for c in j['calls'] if c['caller']==r['routine']),key=lambda c:c['call']);positions=[k for k,(_,o) in enumerate(seq) if o=='call'];ok=ok and len(calls)==len(positions) and len(bs)==2
   for call,pos in zip(calls,positions):
    phase=next(p for p in q['call_phases'] if p['commit']==call['call']);pre,post=masks[pos];ok=ok and call['arguments'][0]['source_binding']==bs[seq[pos][0]]['binding']
    for n,b in enumerate(bs):
     actual={(e['kind'],e['exit_mask'],e['disposal']) for e in b['exit_edges'] if e['from'] in (phase['preflight'],phase['commit'])};want={('resource-precommit',pre[n],dispose(pre[n])),('resource-postcommit',post[n],dispose(post[n]))};ok=ok and actual==want
  rows.append({'sequence':seq,'expected':valid,'verified':r['verified'],'passed':bool(ok)})
  if not ok:print('FAIL',seq,r,flush=True)
print(sum(x['passed'] for x in rows),'/',len(rows),flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
