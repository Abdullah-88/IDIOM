#!/usr/bin/env python3
"""Independent lexical named-loan intervals and statement-CFG lifetime replay.
Source indentation and declaration syntax establish expected active loans;
reported active blocks, exit edges and canonical parents are comparisons only.
This is a bounded named ordinary-value loan oracle, not a FileResource loan gate.
"""
import collections,json,os,re,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib')); rows=[]
def replay(j,source):
 lines=source.splitlines(); blocks={b['id']:b for b in j['blocks']}; edges=j['edges']; bindings={b['id']:b for b in j['bindings']}; reported={l['id']:l for l in j['lexical_loans']}; loans={}; aliases={}; by_line={b['line']:b for b in blocks.values() if b['kind']=='Borrow'}
 for line,t in enumerate(lines,1):
  m=re.fullmatch(r'\s*(borrow|exclusive) (.+) as ([A-Za-z_][A-Za-z_0-9]*) (within|guarding)',t)
  if not m:continue
  mode,operand,alias,ending=m.groups();assert (mode,ending) in (('borrow','within'),('exclusive','guarding')); b=by_line[line];lid=b['id'];indent=len(t)-len(t.lstrip());end=next((k+1 for k in range(line,len(lines)) if lines[k].strip() and not lines[k].lstrip().startswith('--') and len(lines[k])-len(lines[k].lstrip())<=indent),len(lines)+1)
  root=operand.split(' from ')[-1];parent=aliases.get(root);fields=tuple(reversed(operand.split(' from ')[:-1])); exclusive=mode=='exclusive'
  if parent is not None:
   p=loans[parent];assert p['start']<line<p['end'] and (p['exclusive'] or not exclusive);binding=p['binding'];fields=p['path']+fields
  else:
   candidates=[v for v in bindings.values() if v['routine']==b['routine'] and v['name']==root];assert len(candidates)==1,(root,candidates);binding=candidates[0]['id']
  loans[lid]=dict(start=line,end=end,routine=b['routine'],binding=binding,alias=alias,parent=parent,path=fields,exclusive=exclusive);aliases[alias]=lid
 assert loans and loans.keys()==reported.keys()
 def active(v):
  if v<0:return frozenset()
  b=blocks[v];return frozenset(i for i,l in loans.items() if l['routine']==b['routine'] and l['start']<b['line']<l['end'])
 for lid,l in loans.items():
  a=reported[lid];assert a['alias']==l['alias'] and a['binding']==l['binding'] and a['exclusive']==l['exclusive'];assert a.get('reborrow_of','')==(loans[l['parent']]['alias'] if l['parent'] is not None else '')
  assert tuple(filter(None,a.get('path_key','').split('/')))==l['path'],(a,l)
  assert set(a['active_blocks'])=={v for v in blocks if lid in active(v)},(a,l)
  expected={i for i,e in enumerate(edges) if lid in active(e['from']) and lid not in active(e['to'])};assert expected==set(a['exit_edges']),(a,expected)
 adj=collections.defaultdict(list);q=collections.deque();seen=set();normal=exceptional=0
 for e in edges:
  if e['from']==-3:q.append((e['routine'],e['to'],frozenset()))
  else:adj[e['routine'],e['from']].append(e)
 while q:
  rid,u,state=q.popleft();k=(rid,u,state)
  if k in seen:continue
  seen.add(k);assert state==active(u),(k,active(u));assert len(seen)<10000
  if u<0:continue
  for e in adj[rid,u]:
   v=e['to'];target=active(v);entered=target-state;exited=state-target
   assert entered<= {u},(e,entered)
   if entered:
    l=loans[u];assert l['parent'] is None or l['parent'] in state
   if exited:
    if e['issue']:exceptional+=len(exited)
    else:normal+=len(exited)
   # No child can outlive its explicit parent at any reachable vertex.
   for a in target:
    p=loans[a]['parent'];assert p is None or p in target
   q.append((rid,v,(state-exited)|entered))
 return dict(loans=len(loans),states=len(seen),normal_exits=normal,exceptional_exits=exceptional)
fixtures=[R/'tests/e6_r14_alias_composition'/f'{n}.idiom' for n in ('independent','shared_chain','recovery','shared_field')]+[R/'tests/e6_r13_aliases'/f'{n}.idiom' for n in ('root','field','nested','loop','recovery')]
for p in fixtures:
 name=p.parent.name+'-'+p.stem;out=O/(name+'.json');row=dict(case=name,passed=False)
 try:
  proc=subprocess.run([str(C),'semantic','--ownership-required',str(p),str(out)],capture_output=True,env=E,timeout=60);assert proc.returncode==0,proc.stderr
  row.update(replay(json.loads(out.read_text()),p.read_text()),passed=True)
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
assert all(r['passed'] for r in rows),rows
