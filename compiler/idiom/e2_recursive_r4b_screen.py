"""Actual native-family emitter tests, independent runtime expectations; no compiler fallback."""
import json,os,pathlib,subprocess,sys,tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1];EXE=pathlib.Path(sys.argv[1]).resolve();PARENT=pathlib.Path(sys.argv[2]).resolve();OUT=pathlib.Path(sys.argv[3]);rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
LANES=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=150,env=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,'' if ok else got,flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=pathlib.Path(td)
 for case,expected in [('mutual_values','49\n999\nleaf\n'),('mutual_choices','80\n'),('recursive_optional','30\n'),('modules/main','17\n'),('recovery_generic','22\n33\n11\n')]:
  src=ROOT/'tests/e2_recursive_r4b'/f'{case}.idiom';c=w/f'{case.replace(chr(47),chr(95))}.c';old=w/'old.c';old.unlink(missing_ok=True)
  q=run([PARENT,'emit',src,old]);ck(case+' parent rejected',[q[0],old.exists()],[2,False]);q=run([EXE,'emit',src,c]);
  if not ck(case+' emit',q,[0,'','']):continue
  ck(case+' generated heterogeneous walker','static void idiom_family_walk(' in c.read_text(),True)
  for n,(cc,*args) in enumerate(LANES):
   b=w/f'program-{n}';r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if ck(f'{case} lane {n} build',r,[0,'','']):ck(f'{case} lane {n} run',run([b]),[0,expected,''])
  if case=='mutual_values':
   for n,(cc,*args) in enumerate(LANES):
    b=w/f'deep-{n}';r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',f'-DFAMILY_GENERATED_C="{c}"',ROOT/'tests/e2_recursive_r4b/deep_helpers.c','-o',b]);
    if ck(f'deep lane {n} build',r,[0,'','']):ck(f'deep lane {n} run',run([b]),[0,'PASS 44 heterogeneous recursive helper controls\n',''])
 for case,code in [('direct_mutual','S0-T012'),('nested_mutual','S0-T012'),('moved','S0-T013'),('shared_mutation','S0-B002')]:
  src=ROOT/'tests/e2_recursive_r4b'/f'{case}.idiom';c=w/'reject.c';c.write_text('KEEP\n');q=run([EXE,'emit',src,c]);ck(case+' reject',[q[0],q[1],q[2].startswith(f'IDIOM-S1|{code}|'),c.read_text()],[2,'',True,'KEEP\n'])
 for relative in ['tests/e2_recursive_native/mutual.idiom','tests/e2_recursive_r2/back_edge.idiom','tests/e2_optional/recursive_optional.idiom']:
  src=ROOT/relative;c=w/'new.c';c.unlink(missing_ok=True);q=run([EXE,'emit',src,c]);
  if ck(relative+' formerly rejected',q,[0,'','']):
   b=w/'former';r=run(['gcc',*FLAGS,'-O2','-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);ck(relative+' build',r,[0,'',''])
   if r[0]==0:ck(relative+' run',run([b]),[0,'not yet supported\n' if 'optional' in relative else 'not admitted\n',''])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
