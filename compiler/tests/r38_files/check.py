#!/usr/bin/env python3
"""Native typed write and cleanup: strict/ordinary, both C runtimes, error paths."""
import json, os, resource, subprocess, sys, tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]); rows=[]
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def ck(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
def run(args,**kw):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=120,**kw)
def detail(p):return dict(exit=p.returncode,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
def limit():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
with tempfile.TemporaryDirectory() as d:
 w=Path(d); target=w/'out'; source=R/'tests/r38_files/binary.idiom'; strict=w/'strict.c';ordinary=w/'ordinary.c'
 for f in ('unchecked','wrong_type'):
  p=run([C,'check',R/f'tests/r38_files/{f}.idiom']);ck(f+' rejected',p.returncode==2 and b'S0-T004' in p.stderr,detail(p))
 for opts,out in [(['--ownership-required'],strict),([],ordinary)]:
  p=run([C,'emit',*opts,source,out]);ck('emit '+out.stem,p.returncode==0 and not p.stderr,detail(p))
 ck('strict ordinary byte parity',strict.exists() and ordinary.exists() and strict.read_bytes()==ordinary.read_bytes())
 if strict.exists():
  ck('typed runtime lowering',b'idiom_write_bytes_checked(' in strict.read_bytes())
  for cc,flags in [('gcc',['-O2']),('clang',['-O2']),('clang-san',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
   exe=w/cc;p=run([cc.split('-')[0],'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',strict,'-o',exe]);ck(cc+' compile',p.returncode==0,detail(p))
   if p.returncode==0:
    target.write_bytes(b'old');p=run([exe,target,w,w/'no-parent'/'file'],preexec_fn=limit);ck(cc+' roundtrip, invalid bytes and bounds, 400 success/failure pairs',p.returncode==0 and p.stdout==b'400\n' and not p.stderr and target.read_bytes()==bytes([0,128,255,10]),detail(p))
 p=run([C,'build','--ownership-required',R/'tests/r38_files/direct.idiom','-o',w/'direct']);ck('direct protected write build',p.returncode==0,detail(p))
 if p.returncode==0:
  target.write_bytes(b'untouched');p=run([w/'direct',target]);ck('invalid byte failure is catchable and non-destructive',p.returncode==0 and p.stdout==b'caught\n' and target.read_bytes()==b'untouched',detail(p))
 # Exercise generated shared C runtime directly, independent of source module linkage restrictions.
 h=w/'shared_probe.c';h.write_text('''#include "idiom_shared_runtime.h"\nint main(int argc,char **argv){if(argc!=2)return 2;int64_t a[]={0,128,255,10};idiom_list_int l={a,4,4};idiom_write_bytes_checked(argv[1],l);return 0;}\n''')
 for cc in ('gcc','clang'):
  p=run([cc,'-std=c99','-pedantic-errors','-pthread','-O2','-I',R/'bootstrap/user_runtime',h,R/'bootstrap/user_runtime/idiom_shared_runtime.c','-o',w/(cc+'-shared')]);ck(cc+' shared runtime compile',p.returncode==0,detail(p))
  if p.returncode==0:
   p=run([w/(cc+'-shared'),target]);ck(cc+' shared runtime exact bytes',p.returncode==0 and target.read_bytes()==bytes([0,128,255,10]),detail(p))
O.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
