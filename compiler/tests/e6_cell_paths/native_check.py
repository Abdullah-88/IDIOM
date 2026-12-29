"""Native mutable owner admission, exact physical cleanup and independent correlated replay."""
import collections,json,os,subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent.parent/'e6_owner_cells';root=here.parents[1];compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
def run(cmd,code=0):
 p=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True,timeout=180);assert p.returncode==code,(cmd,p.returncode,p.stdout[-500:],p.stderr[-500:]);return p
base=(here/'native_scalar.idiom').read_text();head=base.split('    routine main')[0]
managed=(root/'tests/e6_n11_recovery/managed.idiom').read_text().split('    routine main')[0]
def routine(body):return '    routine main of type action implements\n        resources\n'+body+'        show "done"\n'
def replay(j,c):
 g=j['operation_cfg'];slots={x['site']:x for e in g['resource_cleanup_edges'] for x in e['typed_acquisitions']};order=sorted(slots);ix={x:i for i,x in enumerate(order)};bindings={x['binding']:x for x in g['resource_binding_provenance']};op={x['id']:x['resource_operation'] for x in j['expressions'] if 'resource_operation' in x};
 for bid,v in bindings.items():
  if not v.get('owner_cell'):continue
  assert f'idiom_issue_custom_owner_plan({bid}, {v["acquisition_site"]})' in c
  for site in v['replacement_sites']:assert f'idiom_issue_custom_replacement_plan({bid}, {site})' in c
 def key(e):return e['from'],e['to'],e['kind'],e['issue']
 exits=collections.defaultdict(dict)
 for e in g['resource_cleanup_edges']:exits[key(e)][e['scope']]=[x['site'] for x in e['typed_acquisitions']]
 expected=collections.defaultdict(set);cell_slots={v['acquisition_site'] for v in bindings.values() if v.get('owner_cell')}
 for v in g['resource_cleanup_vectors']:
  seq=exits[key(v)][v['scope']];assert (('owner_sites' in v)==bool(cell_slots.intersection(seq)))
  sites=tuple(int(v['owner_sites'][n:n+10]) for n in range(0,len(v.get('owner_sites','')),10))
  if not sites:sites=(0,)*len(seq)
  assert len(sites)==len(seq)
  expected[v['scope'],*key(v)].add((v['vector'],sites))
 actual=collections.defaultdict(set);seen=set();q=collections.deque();adj=collections.defaultdict(list);commits=failures=0
 zero=tuple((1,0) for _ in order)
 for e in g['edges']:
  if e['from']<0 and e['to']>=0:q.append((e['routine'],e['to'],zero))
  elif e['from']>=0:adj[e['routine'],e['from']].append(e)
 while q:
  rid,node,prior=q.popleft();k=rid,node,prior
  if k in seen:continue
  seen.add(k);assert len(seen)<100000
  for e in adj[rid,node]:
   a=list(prior);success=not e['issue'];o=op.get(node)
   if node in slots:
    i=ix[node];assert a[i][0]==1
    if success:a[i]=(2,node)
   elif o:
    if o['kind']=='replace':
     v=bindings[o['destination_binding']];i=ix[v['acquisition_site']];assert node in v['replacement_sites'] and a[i][0] in (2,4)
     if success:a[i]=(2,node);commits+=1
     else:failures+=1
    elif o['kind'] in ('close','byte'):
     i=ix[bindings[o['source_binding']]['acquisition_site']];assert a[i][0]==2
     if o['kind']=='close':a[i]=(4,a[i][1])
   for scope,seq in exits[key(e)].items():
    if not seq:continue
    actual[scope,*key(e)].add((''.join(str(a[ix[x]][0]) for x in seq),tuple(a[ix[x]][1] if x in cell_slots else 0 for x in seq)))
    for x in seq:a[ix[x]]=(1,0)
   if e['to']>=0:q.append((rid,e['to'],tuple(a)))
   else:assert all(x[0]!=2 for x in a)
 assert actual==expected,{'missing':{str(k):v-actual[k] for k,v in expected.items() if v-actual[k]},'extra':{str(k):v-expected[k] for k,v in actual.items() if v-expected[k]}}
 assert commits and failures;assert "idiom_issue_resource_exact_owner_sites(" in c
 return {'joint_states':len(seen),'commit_edges':commits,'rollback_edges':failures,'exit_vectors':sum(map(len,actual.values()))}
positive={
 'scalar':(base,'10\n20\n20\n30\n30\n0\n40\n40\ndone\n'),
 'managed':(managed+routine('''            create mutable owner of type resource Tracked set to read resource open Tracked at 1
            create first of type Detail set to read resource payload at owner
            attempt
                set owner to read resource open Tracked at 2
                raise Fault taking "reset"
            recover taking err of type Fault then
                create second of type Detail set to read resource payload at owner
                show item at index 0 in words from second
                show item at index 0 in words from first
                set owner to read resource open Tracked at 3
            create third of type Detail set to read resource payload at owner
            show item at index 0 in words from third
'''),'dispose\n1\n2\n1\ndispose\n2\n3\ndispose\n3\ndone\n'),
 'branch':(head+routine('''            create mutable owner of type resource Meter set to read resource open Meter at 1
            create condition of type boolean set to true
            if condition then
                show read resource close at owner
            otherwise
                show "untaken"
            set owner to read resource open Meter at 2
            show read resource payload at owner
'''),'1\n0\n2\n2\ndone\n'),
 'loop':(head+routine('''            create mutable owner of type resource Meter set to read resource open Meter at 1
            create mutable counter of type integer set to 2
            while counter less than 5 loop
                set owner to read resource open Meter at counter
                set counter to counter plus 1
            show read resource payload at owner
'''),'1\n2\n3\n4\n4\ndone\n'),
 'two':(head+routine('''            create mutable owner of type resource Meter set to read resource open Meter at 1
            create mutable other of type resource Meter set to read resource open Meter at 10
            set owner to read resource open Meter at 2
            set other to read resource open Meter at 11
            show read resource payload at owner
            show read resource payload at other
'''),'1\n10\n2\n11\n11\n2\ndone\n'),
}
rows=[]
for name,(text,expect) in positive.items():
 row={'name':name,'passed':False}
 try:
  src=out/(name+'.idiom');src.write_text(text);c=out/(name+'.c');j=out/(name+'.json');strict=out/(name+'-strict.c');run([compiler,'emit',src,c]);run([compiler,'emit','--ownership-required',src,strict]);assert c.read_bytes()==strict.read_bytes();run([compiler,'semantic','--ownership-required',src,j]);row.update(replay(json.loads(j.read_text()),c.read_text()));forced=out/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
  for cc in ['gcc','clang']:
   for mode in ['optimized','sanitizer','forced']:
    exe=out/f'{name}-{cc}-{mode}';opts=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,forced if mode=='forced' else c,'-o',exe]);r=run([exe]);assert r.stdout==expect and not r.stderr,(r.stdout,r.stderr,expect);exe.unlink()
  row.update(passed=True,execution_lanes=6)
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True)
row={'name':'fault-injection','passed':False}
try:
 src=here/'native_fault.idiom';c=out/'fault.c';j=out/'fault.json';run([compiler,'emit','--ownership-required',src,c]);run([compiler,'semantic','--ownership-required',src,j]);row.update(replay(json.loads(j.read_text()),c.read_text()))
 for cc in ['gcc','clang']:
  for mode in ['optimized','sanitizer']:
   exe=out/f'fault-{cc}-{mode}';opts=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,'-DFAIL_AT=1','-include',here/'fault.h',c,'-o',exe]);r=run([exe]);assert r.stdout=='rolled back\n10\n10\n10\ndone\n' and not r.stderr,(r.stdout,r.stderr);exe.unlink()
 row.update(passed=True,fault_lanes=4)
except Exception as e:row['error']=repr(e)
rows.append(row);print(row,flush=True)
neg={
 'immutable':base.replace('create mutable owner','create owner'),
 'move':base.replace('            set owner to read resource open Meter at 20','            create other of type resource Meter set to read resource move at owner'),
 'use-after-close':base.replace('                set owner to read resource open Meter at 40','                show read resource payload at owner'),
 'cross-frame':base.replace('            set owner to read resource open Meter at 20','            resources\n                set owner to read resource open Meter at 20'),
 'copy':base.replace('            set owner to read resource open Meter at 20','            create alias of type resource Meter set to owner'),
}
for name,text in neg.items():
 row={'name':name,'passed':False}
 try:
  src=out/(name+'.idiom');src.write_text(text);c=out/(name+'.c');c.write_text('KEEP\n');
  for opts in ([],['--ownership-required']):
   r=run([compiler,'emit',*opts,src,c],2);assert r.stderr and c.read_text()=='KEEP\n'
  row.update(passed=True,negative_lanes=2)
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True)
(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
