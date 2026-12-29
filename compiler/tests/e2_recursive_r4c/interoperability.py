from pathlib import Path
import json,os,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]); rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
LANES=[('gcc','-O0'),('gcc','-O2'),('clang','-O0'),('clang','-O2'),('gcc','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
ENV=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(cmd):
 q=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=90,env=ENV);return [q.returncode,q.stdout,q.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case, '' if ok else got,flush=True);return ok
with tempfile.TemporaryDirectory() as td:
 w=Path(td)
 for name,expected in [('modules/main','17\n'),('json_navigation','17\nnone\nmissing\n')]:
  c=w/(name.replace('/','_')+'.c');q=run([EXE,'emit',ROOT/'tests/e2_recursive_r4c'/f'{name}.idiom',c])
  if not ck(name+' emit',q,[0,'','']):continue
  ck(name+' family walker','static void idiom_family_walk(' in c.read_text(),True)
  for i,(cc,*flags) in enumerate(LANES):
   b=w/f'program-{i}';q=run([cc,*FLAGS,*flags,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if ck(name+f' lane {i} build',q,[0,'','']):ck(name+f' lane {i} run',run([b]),[0,expected,''])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
