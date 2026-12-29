#!/usr/bin/env python3
"""Strict native file prefix library, binary data and cleanup stress."""
import os,sys,json,subprocess,tempfile,resource
from pathlib import Path
C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]);R=Path(__file__).resolve().parents[2];rows=[]
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def ck(name,ok,detail=None):rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
def run(args,**kw):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=90,**kw)
def limit():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
with tempfile.TemporaryDirectory() as d:
 w=Path(d);c=w/'strict.c';ordinary=w/'ordinary.c';source=R/'tests/r37_files/prefix.idiom';p=run([C,'emit','--ownership-required',source,c]);ck('strict emit',p.returncode==0 and not p.stdout and not p.stderr,p.stderr.decode());p=run([C,'emit',source,ordinary]);ck('ordinary emit',p.returncode==0 and not p.stdout and not p.stderr,p.stderr.decode());ck('byte-identical strict and ordinary C99',c.exists() and ordinary.exists() and c.read_bytes()==ordinary.read_bytes());
 data=w/'data';data.write_bytes(bytes([0,128,255,10,65]));empty=w/'empty';empty.write_bytes(b'');missing=w/'missing';expected=b'0\n3\n0\n128\n255\n5\n0\n128\n255\n10\n65\n0\nabsent\nabsent\nabsent\nabsent\n400\n'
 if c.exists():
  for cc,flags in [('gcc',['-O2']),('clang',['-O2']),('clang-san',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
   x=w/cc;p=run([cc.split('-')[0],'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',x]);ck(cc+' application build',p.returncode==0,p.stderr.decode());
   if p.returncode==0:
    p=run([x,data,empty,missing,w],preexec_fn=limit);ck(cc+' byte/EOF/failure/limit/400-call cleanup',p.returncode==0 and p.stdout==expected and not p.stderr,dict(exit=p.returncode,out=p.stdout.decode(),err=p.stderr.decode()))
O.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
