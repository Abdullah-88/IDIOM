#!/usr/bin/env python3
"""Independent concrete-state worklist for immutable file owners.
Reconstruct lexical cleanup boundaries from source and independently enumerate
all reachable ownership vectors along the emitted operation graph. This is
not a solver for mutable owner cells, custom resources or interprocedural ABI.
"""
import collections,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
def replay(j,source):
 g=j['operation_cfg'];assert g['ordinary_gate'] and not g['unlinked_expressions']
 expr={v['id']:v for v in j['expressions']};blocks={v['id']:v for v in j['blocks']};ops={v['id']:v['resource_operation'] for v in expr.values() if 'resource_operation' in v};lines=source.splitlines()
 # Resource IDs and scope ranges from operation and source declaration data;
 # do not use native cleanup vectors or cleanup edges to infer transitions.
 scopes={};owners={};acquisitions=collections.defaultdict(list)
 for site,op in ops.items():
  assert op['nominal_type']=='FileResource' and op['kind'] in ('open','byte','close')
  scope=op['scope'];owner=op['cleanup_owner'];start=blocks[owner]['line'];indent=len(lines[start-1])-len(lines[start-1].lstrip());end=next(i+1 for i in range(start,len(lines)) if lines[i].strip().startswith('recover ') and len(lines[i])-len(lines[i].lstrip())==indent)
  scopes[scope]=(blocks[owner]['routine'],start,end)
  if op['kind']=='open':acquisitions[scope].append(site);owners[op['destination_binding']]=site
 def key(e):return e['from'],e['to'],e['kind'],e['issue']
 def in_scope(v,scope):
  if v<0:return False
  b=blocks[expr[v]['block']] if v in expr else blocks[v];r,start,end=scopes[scope]
  return b['routine']==r and start<b['line']<end
 def ops2(rid):return [site for scope,sites in acquisitions.items() if scopes[scope][0]==rid for site in sites]
 adj=collections.defaultdict(list);queue=collections.deque();seen=set();expected=collections.defaultdict(set)
 for e in g['edges']:
  rid=e['routine'];u=e['from'];v=e['to']
  if u==-3 and v>=0:queue.append((rid,v,tuple(1 for _ in sorted(ops2(rid)))))
  elif u>=0:adj[rid,u].append(e)
 while queue:
  rid,u,states=queue.popleft();k=(rid,u,states)
  if k in seen:continue
  seen.add(k);assert len(seen)<100000
  slots=sorted(ops2(rid));indices={s:i for i,s in enumerate(slots)};op=ops.get(u)
  for e in adj[rid,u]:
   a=list(states);v=e['to']
   if op:
    if op['kind']=='open':
     i=indices[u];assert a[i]==1
     if not e['issue']:a[i]=2
    else:
     i=indices[owners[op['source_binding']]];assert a[i]==2
     # checked close consumes even on close failure
     if op['kind']=='close':a[i]=4
   for scope,sites in acquisitions.items():
    if scopes[scope][0]!=rid:continue
    if in_scope(u,scope) and not in_scope(v,scope):
     expected[scope,*key(e)].add(''.join(str(a[indices[s]]) for s in sorted(sites,reverse=True)))
     for s in sites:a[indices[s]]=1
    elif not in_scope(u,scope) or not in_scope(v,scope):
     for s in sites:assert a[indices[s]]==1
   if v>=0:queue.append((rid,v,tuple(a)))
   else:assert 2 not in a
 actual=collections.defaultdict(set)
 for row in g['resource_cleanup_vectors']:actual[row['scope'],*key(row)].add(row['vector'])
 assert dict(expected)==dict(actual),{'expected_only':{str(k):v-actual[k] for k,v in expected.items() if v-actual[k]},'actual_only':{str(k):v-expected[k] for k,v in actual.items() if v-expected[k]}}
 return len(seen),sum(map(len,expected.values()))
def fixture(n):
 lines=['module MultiOwnerReplay contains']
 for k in range(2):
  lines += [f'    routine probe{k} of type action taking flag of type boolean implements','        create mutable iteration of type integer set to 0','        while iteration less than 2 loop','            attempt']
  lines += [f'                create file{k}_{i} of type FileResource set to read resource open at "/dev/zero"' for i in range(n)]
  lines += ['                if flag then',f'                    show read resource close at file{k}_0','                otherwise',f'                    show read resource byte at file{k}_0']
  for i in range(1,n):
   lines += [f'                if iteration is {i} then',f'                    show read resource close at file{k}_{i}','                otherwise',f'                    show read resource byte at file{k}_{i}']
  lines += ['                set iteration to iteration plus 1','            recover taking err of type FileResourceFailure then','                set iteration to iteration plus 1']
 lines += ['    routine main of type action implements','        perform probe0 taking true','        perform probe1 taking false'];return '\n'.join(lines)+'\n'
rows=[]
for n in range(1,6):
 src=O/f'owners-{n}.idiom';src.write_text(fixture(n));out=src.with_suffix('.json');p=subprocess.run([str(C),'semantic','--ownership-required',str(src),str(out)],env=E,capture_output=True,timeout=90)
 row={'owners_per_routine':n,'passed':False}
 try:
  assert p.returncode==0,p.stderr
  visits,vectors=replay(json.loads(out.read_text()),src.read_text());row.update(passed=True,reachable_states=visits,exit_vectors=vectors)
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)
