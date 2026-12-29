"""Additional concrete argument and optional interoperability; native emission only."""
from pathlib import Path
import json,subprocess,sys,tempfile,os
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve();OUT=Path(sys.argv[2]);rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=120,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=Path(td);c=w/'program.c';b=w/'program'
 for name,expected in [('nested_argument','7\n'),('concrete_optional','57\n')]:
  c.unlink(missing_ok=True);q=run([EXE,'emit',ROOT/'tests/e2_recursive_r4d'/f'{name}.idiom',c]);
  if ck(name+' emit',q,[0,'','']):
   for cc,args in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
    if ck(name+' '+cc+' build',run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]),[0,'','']):ck(name+' '+cc+' run',run([b]),[0,expected,''])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
