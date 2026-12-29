#!/usr/bin/env python3
"""Reconstruct lexical scope boundaries and mutable physical owner identities.
Only operation/statement CFG and source indentation are inputs to replay;
cleanup vectors (including owner_sites) are used solely as comparison targets.
"""
import collections,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
def replay(j,src):
 g=j['operation_cfg'];assert g['ordinary_gate'] and not g['unlinked_expressions']
 exp={x['id']:x for x in j['expressions']};blocks={x['id']:x for x in j['blocks']};ops={i:x['resource_operation'] for i,x in exp.items() if 'resource_operation' in x};lines=src.splitlines();scopes={};owners={};slots=collections.defaultdict(list)
 for site,op in ops.items():
  if op['kind']!='open':continue
  b=blocks[op['cleanup_owner']]; start=b['line'];ind=len(lines[start-1])-len(lines[start-1].lstrip());end=next((k+1 for k in range(start,len(lines)) if lines[k].strip() and not lines[k].lstrip().startswith('--') and len(lines[k])-len(lines[k].lstrip())<=ind),len(lines)+1)
  scope=op['scope'];scopes[scope]=(b['routine'],start,end);owners[op['destination_binding']]=site;slots[scope].append(site)
 assert owners and any(o['kind']=='replace' for o in ops.values())
 def in_scope(v,scope):
  if v<0:return False
  b=blocks[exp[v]['block']] if v in exp else blocks[v];rid,start,end=scopes[scope];return b['routine']==rid and start<b['line']<end
 def key(e):return e['from'],e['to'],e['kind'],e['issue']
 adj=collections.defaultdict(list);q=collections.deque();seen=set();want=collections.defaultdict(set);commits=rollbacks=0
 allslots=sorted(owners.values());ix={s:i for i,s in enumerate(allslots)};zero=tuple((1,0) for _ in allslots)
 for e in g['edges']:
  if e['from']==-3 and e['to']>=0:q.append((e['routine'],e['to'],zero))
  elif e['from']>=0:adj[e['routine'],e['from']].append(e)
 while q:
  rid,u,state=q.popleft();k=rid,u,state
  if k in seen:continue
  seen.add(k);assert len(seen)<100000
  for e in adj[rid,u]:
   a=list(state);v=e['to'];op=ops.get(u)
   if op:
    kind=op['kind']
    if kind=='open':
     i=ix[u];assert a[i]==(1,0)
     if not e['issue']:a[i]=(2,u)
    elif kind=='replace':
     i=ix[owners[op['destination_binding']]];assert a[i][0] in (2,4)
     if not e['issue']:a[i]=(2,u);commits+=1
     else:rollbacks+=1
    elif kind in ('byte','close'):
     i=ix[owners[op['source_binding']]];assert a[i][0]==2
     if kind=='close':a[i]=(4,a[i][1])
    else:raise AssertionError(kind)
   for scope,sites in slots.items():
    if scopes[scope][0]!=rid:continue
    if in_scope(u,scope) and not in_scope(v,scope):
     stateout=[a[ix[s]] for s in sorted(sites,reverse=True)]
     want[scope,*key(e)].add((''.join(str(x[0]) for x in stateout),''.join(f'{x[1]:010d}' for x in stateout)))
     for s in sites:a[ix[s]]=(1,0)
    elif not in_scope(u,scope) or not in_scope(v,scope):
     for s in sites:assert a[ix[s]]==(1,0)
   if v>=0:q.append((rid,v,tuple(a)))
   else:assert all(x[0]!=2 for x in a)
 got=collections.defaultdict(set)
 for r in g['resource_cleanup_vectors']:got[r['scope'],*key(r)].add((r['vector'],r['owner_sites']))
 assert dict(want)==dict(got),{'missing':{str(k):v-got.get(k,set()) for k,v in want.items() if v-got.get(k,set())},'extra':{str(k):v-want.get(k,set()) for k,v in got.items() if v-want.get(k,set())}}
 assert commits and rollbacks
 return dict(states=len(seen),exact_vectors=sum(map(len,want.values())),commit_edges=commits,rollback_edges=rollbacks)
rows=[]
fixtures={p.stem:p.read_text() for p in sorted(Path(__file__).with_name('cell-fixtures').glob('*.idiom'))}
fixtures['fault']=(R/'tests/e6_owner_cells/native_fault.idiom').read_text()
for name,src in fixtures.items():
 p=O/(name+'.idiom');p.write_text(src);out=p.with_suffix('.json');row=dict(case=name,passed=False)
 try:
  r=subprocess.run([str(C),'semantic','--ownership-required',str(p),str(out)],env=E,capture_output=True,timeout=120);assert r.returncode==0,r.stderr
  row.update(replay(json.loads(out.read_text()),src),passed=True)
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows),rows
