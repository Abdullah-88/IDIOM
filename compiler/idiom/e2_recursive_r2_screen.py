"""Focused native R2 regression; Python is only the test driver."""
import json, os, pathlib, subprocess, sys, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]; EXE=pathlib.Path(sys.argv[1]).resolve(); OUT=pathlib.Path(sys.argv[2]); rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
LANES=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120,env=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,'' if ok else got,flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=pathlib.Path(td)
 for case,expected in [('mixed_tree','leaf\nnew\n12\nleaf\n7\n'),('mixed_choice','end\n42\n40\n'),('nested_dependencies','15\n'),('modules/main','17\nleaf\n')]:
  src=ROOT/'tests/e2_recursive_r2'/f'{case}.idiom';c=w/f'{case.replace(chr(47),chr(95))}.c';q=run([EXE,'emit',src,c]);
  if not ck(case+' emit',q,[0,'','']):continue
  for n,(cc,*args) in enumerate(LANES):
   b=w/f'{case.replace(chr(47),chr(95))}-{n}';r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if ck(f'{case} lane {n} build',r,[0,'','']):ck(f'{case} lane {n} run',run([b]),[0,expected,''])
  if case=='mixed_tree':
   for n,(cc,*args) in enumerate(LANES):
    b=w/f'deep-{n}';r=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',f'-DTREE_GENERATED_C="{c}"',ROOT/'tests/e2_recursive_r2/mixed_helpers.c','-o',b]);
    if ck(f'mixed helper {n} build',r,[0,'','']):ck(f'mixed helper {n} run',run([b]),[0,'PASS 5 mixed recursive helper trials\n',''])
 for src in [*(ROOT/'tests/e2_recursive_r2'/f'{n}.idiom' for n in ('back_edge','nested_self_with_self')),*(ROOT/'tests/e2_recursive_native'/f'{n}.idiom' for n in ('direct','mixed','mutual','moved','shared_mutation','outer_move')),ROOT/'tests/e2/recursive_layout.idiom',ROOT/'tests/e2_optional/recursive_optional.idiom']:
  c=w/'reject.c';c.write_text('KEEP\n');q=run([EXE,'emit',src,c]);ck(str(src.relative_to(ROOT))+' reject',[q[0],q[1],q[2].startswith('IDIOM-S1|'),c.read_text()],[2,'',True,'KEEP\n'])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
