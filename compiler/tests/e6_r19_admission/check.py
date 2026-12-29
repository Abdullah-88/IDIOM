#!/usr/bin/env python3
"""Check expanded native module admission without bypassing per-routine limits."""
import argparse, json, os, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('out',type=Path);a=p.parse_args();c=a.compiler.resolve();parent=a.parent.resolve();o=a.out.resolve();o.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[2]
env={**os.environ,'IDIOM_STDLIB_DIR':str(root/'stdlib'),'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime')}; rows=[]
def run(*args):
 try:
  r=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=180);return (r.returncode,r.stdout,r.stderr)
 except subprocess.TimeoutExpired:return (124,'','timeout')
def record(name, ok, detail=None):
 rows.append(dict(case=name,passed=bool(ok),detail=detail));(o/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL', '' if ok else str(detail)[:1000],flush=True)
def write(name,text):
 f=o/(name+'.idiom');f.write_text(text);return f
def routines(counts, managed=True):
 s='module MultiBudget contains\n'
 for k,n in enumerate(counts):
  s+=f'    routine work{k} of type calculation taking seed of type integer giving back integer implements\n'
  s+='        create mutable acc of type list of string set to empty list of string\n' if managed else ''
  for j in range(n-(2 if managed else 1)):s+=f'        create v{j} of type integer set to seed plus {j}\n'
  if managed:s+='        append "value" into acc\n        verify length of acc is 1\n'
  s+='        give back seed\n'
 s+='    routine main of type action implements\n'
 for k in range(len(counts)):s+=f'        show work{k} taking {k+10}\n'
 return s
# A real import boundary forces merged library admission, not just single-source cases.
lib=o/'BudgetLibrary.idiom';lib.write_text(routines([32,32,32]).replace('MultiBudget','BudgetLibrary').replace('module BudgetLibrary contains\n','module BudgetLibrary contains\n    export work0\n    export work1\n    export work2\n').split('    routine main')[0]);imp=write('imported','module Imported contains\n    import work0 from BudgetLibrary\n    import work1 from BudgetLibrary\n    import work2 from BudgetLibrary\n    routine main of type action implements\n        show work0 taking 10\n        show work1 taking 11\n        show work2 taking 12\n')
positive=[('sixtyfour',write('sixtyfour',routines([64])), '10\n',False),('multi96',write('multi96',routines([32,32,32])), '10\n11\n12\n',True),('multi256',write('multi256',routines([64,64,64,64])), '10\n11\n12\n13\n',True),('imported',imp,'10\n11\n12\n',True),('stdlib',root/'tests/e6_r19_admission/stdlib.idiom','/b/c\n/a/b\n42\n42\n123\n3\n',True)]
for name,f,expected,novel in positive:
 baseline=o/(name+'.base.c'); ordinary=o/(name+'.c');strict=o/(name+'.strict.c');report=o/(name+'.json')
 r=run(parent,'emit',f,baseline);record(name+'-base-ordinary',r[0]==0,r)
 if novel:
  r=run(parent,'check','--ownership-required',f);record(name+'-base-strict-rejected',r[0]!=0 and 'E6B-ADM002' in ''.join(r[1:]),r)
 r=run(c,'emit',f,ordinary);record(name+'-ordinary',r[0]==0,r)
 r=run(c,'emit','--ownership-required',f,strict);record(name+'-strict-parity',r[0]==0 and ordinary.exists() and strict.read_bytes()==ordinary.read_bytes()==baseline.read_bytes(),r)
 if r[0]:continue
 r=run(c,'semantic','--ownership-required',f,report)
 ok=r[0]==0
 if ok:
  j=json.loads(report.read_text());ok=j['operation_cfg']['ordinary_gate'] is True and len(j['bindings'])>=64
 record(name+'-authoritative-report',ok,r)
 for cc,opts in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=o/(name+'-'+cc);r=run(cc,'-std=c99','-pedantic-errors','-pthread','-I',root/'bootstrap/user_runtime',*opts,strict,'-o',exe);record(name+'-'+cc+'-build',r[0]==0,r)
  if r[0]==0:
   r=run(exe);record(name+'-'+cc+'-run',r==(0,expected,''),r)
for name,src,diag in [('local65',routines([65]),'E6B-ADM002'),('total257',routines([64,64,64,64,1],False),'E6B-ADM002'),('unsupported', (root/'tests/e6b_cells/multi_handler.idiom').read_text(),'E6B-ADM001')]:
 f=write(name,src);dest=o/(name+'.protected.c');dest.write_text('KEEP\n');r=run(c,'emit','--ownership-required',f,dest);record(name+'-reject',r[0]!=0 and diag in ''.join(r[1:]) and dest.read_text()=='KEEP\n',r)
# Check a genuine ownership violation in a large otherwise admissible module.
s=routines([32,32,32]);s=s.replace('        show work0 taking 10','        create mutable bad of type string set to "bad"\n        create moved of type string set to move bad\n        show bad\n        show work0 taking 10');f=write('use_after_move',s);dest=o/'bad.c';r=run(c,'emit','--ownership-required',f,dest);record('use-after-move-rejected',r[0]!=0 and not dest.exists() and 'E6B-ADM002' not in ''.join(r[1:]),r)
# Real managed library probes retain the exact diagnostic on failure.
for name in ['calendar','json','query','tree']:
 f=root/'tests/e1_e5_r15'/(name+'.idiom');r=run(c,'check','--ownership-required',f);print('LIBRARY',name,r,flush=True);(o/(name+'-library.json')).write_text(json.dumps(r))
print(f'{sum(x["passed"] for x in rows)}/{len(rows)} checks');raise SystemExit(not all(x['passed'] for x in rows))
