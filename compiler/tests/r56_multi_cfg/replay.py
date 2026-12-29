#!/usr/bin/env python3
"""Independent concrete-state oracle for the bounded multi-file call profile.
Derives masks from source acquisition order, argument permutation and straight-line
callee operations. Native canonical IDs label events; native masks are never oracle inputs.
"""
import json,os,random,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'));rng=random.Random(5603);results=[]
def get(*args):
 z=subprocess.run([str(exe),*map(str,args)],env=env,capture_output=True,timeout=60);assert z.returncode==0,(z.stdout,z.stderr)
def source(n,perm,ops):
 s='module Probe contains\n    routine consume of type action taking '+' and '.join(f'f{i} of type FileResource' for i in range(n))+' implements\n'
 for op,i in ops:s+=f'        show read resource {op} at f{i}\n'
 s+='    routine main of type action implements\n        attempt\n'
 for i in range(n):s+=f'            create owner{i} of type FileResource set to read resource open at "/dev/zero"\n'
 s+='            perform consume taking '+' and '.join(f'owner{i}' for i in perm)+'\n        recover taking failure of type FileResourceFailure then\n            show "caught"\n        show "done"\n';return s
for k in range(42):
 n=2+k%7;perm=list(range(n));rng.shuffle(perm);ops=[];live=list(range(n));
 # Interleave reads and closes, leaving a random subset live for implicit finish.
 for j in range(2*n):
  if not live:break
  i=rng.choice(live);op='close' if rng.randrange(3)==0 else 'byte';ops.append((op,i));
  if op=='close':live.remove(i)
 name=f'case-{k:02d}';p=out/(name+'.idiom');p.write_text(source(n,perm,ops));a=out/(name+'-signatures.json');b=out/(name+'-cfg.json')
 try:
  get('semantic','--resource-signatures',p,a);get('semantic','--resource-cfg-check',p,b);sig=json.loads(a.read_text());report=json.loads(b.read_text());assert report['post_type_checked'];q=report['cfg'];assert len(q['parameters'])==n and len(q['callers'])==1 and len(q['call_phases'])==1
  assert all(r['verified'] for r in q['parameters']+q['callers']);call=sig['calls'][0];args=call['arguments'];assert len(args)==n and not any(x['duplicate_source'] for x in args)
  param_by={r['parameter_binding']:r for r in q['parameters']};caller_by={r['binding']:r for r in q['callers'][0]['bindings']};assert len(caller_by)==n
  # Map parameter positions to canonical caller binding by the explicit permutation.
  owner_bindings=[None]*n
  for param,owner in enumerate(perm):owner_bindings[owner]=args[param]['source_binding']
  assert len(set(owner_bindings))==n
  acquisition=[caller_by[x]['exit_edges'][0]['acquisition_site'] for x in owner_bindings];phase=q['call_phases'][0]
  comparisons=0
  for i,binding in enumerate(owner_bindings):
   row=caller_by[binding];assert len(row['exit_edges'])==n+3
   expected={site: (2 if i<j else 1,'exception') for j,site in enumerate(acquisition)};expected.update({phase['preflight']:(2,'resource-precommit'),phase['commit']:(4,'resource-postcommit')})
   for edge in row['exit_edges']:
    assert edge['binding']==binding and edge['acquisition_site']==acquisition[i]
    if edge['kind']=='next':assert edge['exit_mask']==4 and not edge['issue']
    else:
     assert edge['from'] in expected and (edge['exit_mask'],edge['kind'])==expected.pop(edge['from']) and edge['issue']=='FileResourceFailure'
    comparisons+=1
   assert not expected
  # Assign operation origins using each parameter's canonical event identities.
  per_param=[list(param_by[x['parameter_binding']]['states']) for x in args];origins=[]
  for op,i in ops:
   state=per_param[i].pop(0);assert state['kind']==('read' if op=='byte' else 'move') and state['before_mask']==2
   origins.append(state['site'])
  assert all(not x for x in per_param)
  current=[2]*n;expected_by=[{} for _ in range(n)]
  for origin,(op,i) in zip(origins,ops):
   if op=='close':current[i]=4
   for j in range(n):expected_by[j][origin]=current[j]
  for j,arg in enumerate(args):
   row=param_by[arg['parameter_binding']];assert len(row['exit_edges'])==len(ops)+1
   for e in row['exit_edges']:
    if e['kind']=='next':assert not e['issue'] and e['exit_mask']==current[j]
    else:assert e['issue']=='FileResourceFailure' and e['exit_mask']==expected_by[j].pop(e['from'])
    comparisons+=1
   assert not expected_by[j]
  results.append(dict(case=name,owners=n,operations=len(ops),exact_cells=comparisons,passed=True));print(name,'PASS',comparisons,flush=True)
 except Exception as e:results.append(dict(case=name,owners=n,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
(out/'summary.json').write_text(json.dumps(dict(cases=len(results),passed=sum(r['passed'] for r in results),exact_cells=sum(r.get('exact_cells',0) for r in results),rows=results),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in results))
