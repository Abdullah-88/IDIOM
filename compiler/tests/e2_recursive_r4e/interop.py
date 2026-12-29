"""R4e deep generated helper and qualified generic-family controls."""
import json,os,sys,tempfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];EXE=Path(sys.argv[1]).resolve();OUT=Path(sys.argv[2]);rows=[]
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
lanes=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
def run(*cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,'' if ok else str(got)[:500],flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=Path(td);c=w/'program.c';b=w/'program';root=ROOT/'tests/e2_recursive_r4e'
 for fixture,expected in [('mixed','PASS 43 generic family helper controls\n'),('modules/main','hello\nroot\n')]:
  if not ck(fixture+' emit',run(EXE,'emit',root/(fixture+'.idiom'),c),[0,'','']):continue
  for i,(cc,*args) in enumerate(lanes):
   src=[f'-DFAMILY_GENERATED_C="{c}"',root/'deep_helpers.c'] if fixture=='mixed' else [c]
   if ck(fixture+f' lane {i} build',run(cc,*flags,*args,'-I',ROOT/'bootstrap/user_runtime',*src,'-o',b),[0,'','']):ck(fixture+f' lane {i} run',run(b),[0,expected,''])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
