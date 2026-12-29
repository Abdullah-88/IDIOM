#!/usr/bin/env python3
"""Independent three-owner path enumeration of branch + loop + exceptional call edges.
Monotone live->consumed states need at most two repetitions to witness invalidity.
This checks diagnostic evidence, not execution of resource-bearing signatures.
"""
import itertools,json,os,sys,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
# branch operations affect either owner, loop either reads or consumes one,
# final call always consumes the first or second owner.
choices=[(i,op) for i in range(3) for op in ('read','close','call')]+[(0,'none')]
cases=list(itertools.product(choices,choices,choices,[(0,'call'),(1,'call'),(2,'call')]))
# deterministic stratification; keep native projection batches bounded.
cases=cases[::29];rows=[]
def stmt(op):
 k,o=op;return 'show 0' if o=='none' else {'read':'show read resource byte at ','close':'show read resource close at ','call':'perform consume taking '}[o]+('firstFile','secondFile','thirdFile')[k]
def oracle(seq):
 masks={};valid=True
 for branch in (0,1):
  for iterations in range(3):
   st=[2,2,2]
   for pos in [branch]+[2]*iterations+[3]:
    k,o=seq[pos]
    if o=='none':continue
    if st[k]!=2:valid=False;break
    pre=st[:]
    if o!='read':st[k]=4
    if o=='call':
     m=masks.setdefault(pos,[[0,0,0],[0,0,0]])
     for n in range(3):m[0][n]|=pre[n];m[1][n]|=st[n]
 return valid,masks
def dispose(m):return 'live' if m==2 else 'conditional' if m in (3,6,7) else 'none'
for start in range(0,len(cases),10):
 batch=cases[start:start+10];lines=['module TripleBranchLoop contains','    routine consume of type action taking f of type FileResource implements','        show read resource byte at f']
 for i,(a,b,c,d) in enumerate(batch):
  lines += [f'    routine probe_{i} of type action implements','        attempt','            create firstFile of type FileResource set to read resource open at "/dev/zero"','            create secondFile of type FileResource set to read resource open at "/dev/zero"','            create thirdFile of type FileResource set to read resource open at "/dev/zero"','            if true then','                '+stmt(a),'            otherwise','                '+stmt(b),'            while false loop','                '+stmt(c),'            '+stmt(d),'        recover taking failure of type FileResourceFailure then','            show 0']
 lines+=['    routine main of type action implements','        show 0'];src=O/f'batch-{start}.idiom';src.write_text('\n'.join(lines)+'\n');dst=src.with_suffix('.json');p=subprocess.run([str(C),'semantic','--resource-signatures',str(src),str(dst)],env=E,capture_output=True,timeout=90);assert p.returncode==0,p.stderr
 j=json.loads(dst.read_text());q=j['resource_cfg_probe'];assert 'rejection' not in q,q;names={r['routine']:r['name'] for r in j['routines']};by={names[r['routine']]:r for r in q['callers']}
 for i,seq in enumerate(batch):
  valid,masks=oracle(seq);r=by[f'probe_{i}'];ok=r['verified']==valid
  if not valid:ok=ok and 'bindings' not in r
  else:
   bs=sorted(r['bindings'],key=lambda b:b['binding']);calls=sorted((c for c in j['calls'] if c['caller']==r['routine']),key=lambda c:c['call']);positions=[k for k,(_,o) in enumerate(seq) if o=='call'];ok=ok and len(calls)==len(positions) and len(bs)==3
   # AST ordering of if branches is not source ordering. Compare the
   # multiset of canonical consumed bindings and exact edge obligations.
   def expected(pos):
    pre,post=masks[pos]
    return (bs[seq[pos][0]]['binding'],tuple((pre[n],dispose(pre[n]),post[n],dispose(post[n])) for n in range(3)))
   def observed(call):
    phase=next(p for p in q['call_phases'] if p['commit']==call['call']);obligations=[]
    for b in bs:
     actual=[e for e in b['exit_edges'] if e['from'] in (phase['preflight'],phase['commit'])]
     pre=[e for e in actual if e['kind']=='resource-precommit'];post=[e for e in actual if e['kind']=='resource-postcommit']
     if len(pre)!=1 or len(post)!=1:return None
     obligations.append((pre[0]['exit_mask'],pre[0]['disposal'],post[0]['exit_mask'],post[0]['disposal']))
    return (call['arguments'][0]['source_binding'],tuple(obligations))
   actual=[observed(c) for c in calls];ok=ok and None not in actual and sorted(actual)==sorted(expected(pos) for pos in positions)
  rows.append({'sequence':seq,'expected':valid,'verified':r['verified'],'passed':bool(ok)})
  if not ok:print('FAIL',seq,r,flush=True)
print(sum(x['passed'] for x in rows),'/',len(rows),flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
