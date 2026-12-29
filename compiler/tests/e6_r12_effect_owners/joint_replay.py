"""Independent replay of correlated resource slots from published semantic CFG.
The compiler's graph and provenance are inputs, not an independent source parser.
The promotion operation is cross-checked against its emitted native call.
"""
from collections import defaultdict, deque
import re

def replay(j,c):
 g=j['operation_cfg'];reports=g['resource_joint_flows'];assert len(reports)==1,reports
 report=reports[0];rid=report['routine'];slots={x['site']:x for e in g['resource_cleanup_edges'] for x in e['typed_acquisitions']};order=sorted(slots);ix={s:i for i,s in enumerate(order)}
 bindings={x['binding']:x for x in g['resource_binding_provenance']};cells={v['acquisition_site'] for v in bindings.values() if v.get('owner_cell')}
 ops={x['id']:x['resource_operation'] for x in j['expressions'] if 'resource_operation' in x}
 transfers={s:(x['transfer_from'],s) for s,x in slots.items() if 'transfer_from' in x};promoted={s:x['promotion_from'] for s,x in slots.items() if 'promotion_from' in x}
 for src,dst in promoted.items():
  # Native promotion call exposes origin, source binding and both slots.
  pattern=rf'idiom_issue_note_origin\([^,]+, (\d+)\), \(idiom_promoted_{src} = idiom_custom_(?:owner_)?promote_planned\([^\n]*?, {dst}, {src}\)'
  m=re.search(pattern,c);assert m,(pattern,c[-2000:]);transfers[int(m[1])]=(dst,src)
 def key(e):return e['from'],e['to'],e['kind'],e['issue']
 exits=defaultdict(dict)
 for e in g['resource_cleanup_edges']:
  seq=[x['site'] for x in e['typed_acquisitions']]
  if seq:exits[key(e)][e['scope']]=seq
 expected=defaultdict(set)
 for v in g['resource_cleanup_vectors']:
  seq=exits[key(v)][v['scope']];sites=v.get('owner_sites','');assert bool(sites)==bool(cells.intersection(seq))
  expected[v['scope'],*key(v)].add((v['vector'],sites))
 actual=defaultdict(set);adj=defaultdict(list);q=deque();seen=set();commits=rollbacks=0;zero=tuple((1,0) for _ in order)
 for e in g['edges']:
  if e['routine']!=rid:continue
  if e['from']<0 and e['to']>=0:q.append((e['to'],zero))
  elif e['from']>=0:adj[e['from']].append(e)
 while q:
  n,prior=q.popleft();k=n,prior
  if k in seen:continue
  seen.add(k);assert len(seen)<=65536
  live=[x[1] for x in prior if x[0]==2];assert len(live)==len(set(live)),(n,prior)
  for e in adj[n]:
   a=list(prior);success=not e['issue'];o=ops.get(n)
   if n in transfers:
    src,dst=transfers[n];si,di=ix[src],ix[dst];assert a[si][0]==2 and a[di][0]==1,(n,prior)
    if success:a[di]=(2,a[si][1]);a[si]=(4,a[si][1]);commits+=1
    else:rollbacks+=1
   elif n in slots:
    i=ix[n]
    if n in promoted:assert a[i][0]==2,(n,prior)
    else:
     assert a[i][0]==1,(n,prior)
     if success:a[i]=(2,n)
   elif o:
    if o['kind']=='replace':
     v=bindings[o['destination_binding']];i=ix[v['acquisition_site']];assert n in v['replacement_sites'] and a[i][0] in (2,4)
     if success:a[i]=(2,n)
    elif o['kind'] in ('close','byte','move'):
     i=ix[bindings[o['source_binding']]['acquisition_site']];assert a[i][0]==2,(n,prior)
     if o['kind']=='close':a[i]=(4,a[i][1])
   for scope,seq in exits[key(e)].items():
    sites=''.join(f'{a[ix[s]][1] if s in cells else 0:010d}' for s in seq) if cells.intersection(seq) else ''
    actual[scope,*key(e)].add((''.join(str(a[ix[s]][0]) for s in seq),sites))
    for s in seq:a[ix[s]]=(1,0)
   if e['to']>=0:q.append((e['to'],tuple(a)))
   else:assert tuple(a)==zero,(n,a)
 assert actual==expected,{'missing':{str(k):v-actual[k] for k,v in expected.items() if v-actual[k]},'extra':{str(k):v-expected[k] for k,v in actual.items() if v-expected[k]}}
 res={'routine':rid,'slots':len(slots),'scopes':len({k[0] for k in expected}),'states':len(seen),'commits':commits,'rollbacks':rollbacks,'projections':sum(map(len,actual.values()))}
 assert res==report,(res,report)
 return res
