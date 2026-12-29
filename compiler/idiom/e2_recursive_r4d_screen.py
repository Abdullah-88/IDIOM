"""Native same-key recursive generic specialization tests. No compiler fallback."""
from pathlib import Path
import sys, json, tempfile, subprocess, os
ROOT=Path(__file__).resolve().parents[1]
EXE,PARENT,OUT=map(lambda s:Path(s).resolve(),sys.argv[1:4]); rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
LANES=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120,env=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,'' if ok else got,flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=Path(td);c=w/'program.c';b=w/'program';src=w/'case.idiom'
 for case,expected in [('tree','17\n'),('multiple','17\n99\nhello\n42\n'),('modules/main','31\n')]:
  f=ROOT/'tests/e2_recursive_r4d'/f'{case}.idiom';c.unlink(missing_ok=True);q=run([PARENT,'emit',f,c]);ck(case+' parent rejected',[q[0],c.exists()],[2,False]);q=run([EXE,'emit',f,c]);
  if not ck(case+' emit',q,[0,'','']):continue
  for n,(cc,*args) in enumerate(LANES):
   r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if ck(f'{case} lane {n} build',r,[0,'','']):ck(f'{case} lane {n} run',run([b]),[0,expected,''])
  if case=='tree':
   for n,(cc,*args) in enumerate(LANES):
    r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',f'-DGENERATED_C="{c}"',ROOT/'tests/e2_recursive_r4d/deep_helpers.c','-o',b]);
    if ck(f'deep lane {n} build',r,[0,'','']):ck(f'deep lane {n} run',run([b]),[0,'PASS 42 generic recursive helper controls\n',''])
 # Every admitted edge retains the formal argument; list depth is the established parser bound.
 for depth in range(1,34):
  lists='list of '*depth
  src.write_text(f'module Depth contains\n    blueprint Node generic over T defines\n        property value of type T\n        property children of type {lists}Node of T\n    routine main of type action implements\n        create leaf of type Node of integer set to build Node of integer providing\n            value as 17\n            children as empty {lists}Node of integer\n        show value from leaf\n')
  c.write_text('KEEP\n');r=run([EXE,'emit',src,c]);
  if depth==33:ck('depth 33 rejected',[r[0],r[1],c.read_text()],[2,'','KEEP\n']);continue
  if ck(f'depth {depth} emit',r,[0,'','']):
   r=run(['gcc',*FLAGS,'-O0','-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if ck(f'depth {depth} build',r,[0,'','']):ck(f'depth {depth} run',run([b]),[0,'17\n',''])
 # Unused declarations must still be checked. Compare old diagnostics exactly.
 negatives={
  'direct':'    blueprint Node generic over T defines\n        property child of type Node of T\n',
  'mixed-direct':'    blueprint Node generic over T defines\n        property child of type Node of T\n        property children of type list of Node of T\n',
  'growth':'    blueprint Node generic over T defines\n        property children of type list of Node of list of T\n',
  'fixed-argument':'    blueprint Node generic over T defines\n        property children of type list of Node of integer\n',
  'mutual':'    blueprint A generic over T defines\n        property children of type list of B of T\n    blueprint B generic over U defines\n        property children of type list of A of U\n',
  'invalid-field':'    blueprint Node generic over T defines\n        property children of type list of Node of T\n        property bad of type Missing\n',
 }
 for case,decl in negatives.items():
  src.write_text('module Negative contains\n'+decl+'    routine main of type action implements\n        show 1\n');c.write_text('KEEP\n');old=run([PARENT,'emit',src,c]);new=run([EXE,'emit',src,c]);ck(case+' preserved rejection',[old[0],new,c.read_text()],[2,old,'KEEP\n'])
 for case in ['examples/s04negative/25_generic_cycle.idiom','examples/s05negative/11_unused_generic_blueprint_cycle.idiom']:
  c.write_text('KEEP\n');old=run([PARENT,'emit',ROOT/case,c]);new=run([EXE,'emit',ROOT/case,c]);ck(case+' preserved rejection',[old[0],new,c.read_text()],[2,old,'KEEP\n'])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
