#!/usr/bin/env python3
"""Independent path oracle for the bounded caller CFG: nested zero, one and repeated loop iterations."""
import itertools,json,os,sys,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
ops={'read':'show read resource byte at owner','close':'show read resource close at owner','call':'perform consume taking owner','none':'show 0'}
cases=[x for x in itertools.product(ops,repeat=3) if 'call' in x]
lines=['module NestedReplay contains','    routine consume of type action taking f of type FileResource implements','        show read resource byte at f']
for i,(before,body,after) in enumerate(cases):
 lines += [f'    routine probe_{i} of type action implements','        attempt','            create owner of type FileResource set to read resource open at "/dev/zero"','            '+ops[before],'            while false loop','                while false loop','                    '+ops[body],'            '+ops[after],'        recover taking failure of type FileResourceFailure then','            show 0']
lines += ['    routine main of type action implements','        show 0'];src=O/'nested.idiom';src.write_text('\n'.join(lines)+'\n');dst=O/'nested.json';p=subprocess.run([str(C),'semantic','--resource-signatures',str(src),str(dst)],env=E,capture_output=True,timeout=120);assert p.returncode==0,(p.returncode,p.stderr)
j=json.loads(dst.read_text());q=j['resource_cfg_probe'];assert 'rejection' not in q,q;names={r['routine']:r['name'] for r in j['routines']};by={names[r['routine']]:r for r in q['callers']}
def simulate(path):
 live=True
 for op in path:
  if op=='none':continue
  if not live:return False
  if op in ('close','call'):live=False
 return True
rows=[]
for i,(a,b,c) in enumerate(cases):
 # Only two abstract states and monotonic consumption: any violation is
 # observable in zero, one or two iterations. Native solver ignores constants.
 valid=all(simulate((a,)+(b,)*sum(counts)+(c,)) for outer in range(3) for counts in itertools.product(range(3),repeat=outer));r=by[f'probe_{i}'];ok=r['verified']==valid
 if not valid:ok=ok and 'bindings' not in r
 if valid:
  for binding in r['bindings']:
   for call in (s for s in binding['states'] if s['kind']=='move' and any(p['commit']==s['site'] for p in q['call_phases'])):
    phase=next(p for p in q['call_phases'] if p['commit']==call['site']);actual={(e['kind'],e['exit_mask'],e['disposal']) for e in binding['exit_edges'] if e['from'] in (phase['preflight'],phase['commit'])};ok=ok and call['before_mask']==2 and actual=={('resource-precommit',2,'live'),('resource-postcommit',4,'none')}
 rows.append(dict(before=a,loop=b,after=c,expected=valid,verified=r['verified'],passed=bool(ok)))
 if not ok:print('FAIL',i,a,b,c,valid,r,flush=True)
summary=dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows);(O/'nested-summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
