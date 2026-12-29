"""R4e invariant generic-family admission: native emit, C execution and independent graph oracle."""
import itertools,json,os,sys,tempfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
EXE,PARENT,OUT=(Path(x).resolve() for x in sys.argv[1:4])
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
lanes=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
rows=[]
def run(*cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(name,got,want):
 ok=got==want;rows.append(dict(case=name,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',name,'' if ok else str(got)[:500],flush=True);return ok
# Reachability oracle uses transitive closure, independent of compiler's DFS stack.
def direct_cycle(n,edges):
 d=[[False]*n for _ in range(n)]
 for a,b,k in edges:
  if k==1:d[a][b]=True
 for k in range(n):
  for i in range(n):
   for j in range(n):d[i][j]|=d[i][k] and d[k][j]
 return any(d[i][i] for i in range(n))
def source(n,edges,reverse=False):
 names='ABC';formals='TUV';parts=['module GraphCase contains\n']
 for a in (reversed(range(n)) if reverse else range(n)):
  parts.append(f'    blueprint {names[a]} generic over {formals[a]} defines\n        property value of type {formals[a]}\n')
  for aa,b,k in edges:
   if aa==a and k:
    parts.append(f'        property edge{b} of type '+('list of '*(k-1))+f'{names[b]} of {formals[a]}\n')
 parts.append('    routine main of type action implements\n')
 for a in range(n):
  parts.append(f'        create v{a} of type list of {names[a]} of integer set to empty list of {names[a]} of integer\n')
 parts.append('        show 1\n');return ''.join(parts)
with tempfile.TemporaryDirectory() as tmp:
 w=Path(tmp);c=w/'case.c';b=w/'case';src=w/'case.idiom'
 for name,expected in [('mixed','17\n'),('mutual','17\n23\n')]:
  f=ROOT/'tests/e2_recursive_r4e'/f'{name}.idiom';c.write_text('KEEP\n');old=run(PARENT,'emit',f,c);ck(name+' old reject',[old[0],c.read_text()],[2,'KEEP\n']);r=run(EXE,'emit',f,c)
  if ck(name+' emit',r,[0,'','']):
   for i,(cc,*args) in enumerate(lanes):
    if ck(f'{name} lane {i} build',run(cc,*flags,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b),[0,'','']):ck(f'{name} lane {i} run',run(b),[0,expected,''])
 # All 256 two-vertex graphs with no edge/direct/list/double-list.
 for keys in itertools.product(range(4),repeat=4):
  edges=[(a,b,k) for (a,b),k in zip(itertools.product(range(2),repeat=2),keys)];src.write_text(source(2,edges));c.write_text('KEEP\n');r=run(EXE,'emit',src,c);label='graph '+''.join(map(str,keys));bad=direct_cycle(2,edges)
  if bad:ck(label,[r[0],r[1],r[2].split('|')[1] if '|' in r[2] else r[2],c.read_text()],[2,'','S0-T012','KEEP\n'])
  else:
   if ck(label+' emit',r,[0,'','']):
    if ck(label+' build',run('gcc',*flags,'-O0','-I',ROOT/'bootstrap/user_runtime',c,'-o',b),[0,'','']):ck(label+' run',run(b),[0,'1\n',''])
 # Three-vertex cycle, in both declaration orders, with every combination of direct/list/double-list edges.
 for keys in itertools.product(range(1,4),repeat=3):
  edges=[(0,1,keys[0]),(1,2,keys[1]),(2,0,keys[2])]
  for rev in (False,True):
   src.write_text(source(3,edges,rev));c.write_text('KEEP\n');r=run(EXE,'emit',src,c);label='three '+str(keys)+' '+str(rev)
   if direct_cycle(3,edges):ck(label,[r[0],r[1],r[2].split('|')[1] if '|' in r[2] else r[2],c.read_text()],[2,'','S0-T012','KEEP\n'])
   elif ck(label+' emit',r,[0,'','']):
    if ck(label+' build',run('gcc',*flags,'-O0','-I',ROOT/'bootstrap/user_runtime',c,'-o',b),[0,'','']):ck(label+' run',run(b),[0,'1\n',''])
 # Changing arguments in any cyclic edge must not be mistaken for an invariant cycle.
 for form in ('list of T','integer','B of T'):
  for indirect in ('','list of ','list of list of '):
   for rev in (False,True):
    ds=[f'    blueprint A generic over T defines\n        property edge of type {indirect}B of {form}\n','    blueprint B generic over U defines\n        property edge of type list of A of U\n'];src.write_text('module Bad contains\n'+''.join(ds[::-1] if rev else ds)+'    routine main of type action implements\n        show 1\n');c.write_text('KEEP\n');old=run(PARENT,'emit',src,c);new=run(EXE,'emit',src,c);ck('noninvariant '+str((form,indirect,rev)),[old[0],new,c.read_text()],[2,old,'KEEP\n'])
 for f in ['examples/s04negative/25_generic_cycle.idiom','examples/s05negative/11_unused_generic_blueprint_cycle.idiom']:
  c.write_text('KEEP\n');old=run(PARENT,'emit',ROOT/f,c);new=run(EXE,'emit',ROOT/f,c);ck('preserved '+f,[old[0],new,c.read_text()],[2,old,'KEEP\n'])
OUT.write_text(json.dumps(rows,indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));sys.exit(not all(r['passed'] for r in rows))
