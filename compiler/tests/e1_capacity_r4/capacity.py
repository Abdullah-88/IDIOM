"""Native capacity boundary controls. No compiler implementation in Python."""
from pathlib import Path
import json, os, subprocess, sys, tempfile, time, hashlib, resource, re
ROOT = Path(__file__).resolve().parents[2]
exe = Path(sys.argv[1]).resolve()
parent = Path(sys.argv[2]).resolve()
out = Path(sys.argv[3])
old = 1 << 20
new = 2 << 20
rows = []
def cap():
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (180,181))
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    resource.setrlimit(resource.RLIMIT_STACK,(8*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,)*2)
def call(binary, src, dst):
    start = time.monotonic()
    p = subprocess.run([str(binary),str(src),str(dst)], capture_output=True,timeout=190,preexec_fn=cap)
    return p, time.monotonic()-start
def pad(b,n):
    extra=n-len(b)
    if extra<0: raise ValueError('negative padding')
    # Bounded line widths, exact byte count; a trailing comment or newline.
    line=b'--'+b'x'*1021+b'\n'
    q,r=divmod(extra,len(line))
    return b+line*q+(b'\n' if r==1 else b'--'+b'x'*(r-2) if r>=2 else b'')
def check(name,src,dst,expected=None,diag=None,binary=exe,allow_line_shift=False,combined_bytes=None):
    dst.write_bytes(b'KEEP\n')
    p,elapsed=call(binary,src,dst)
    raw=dst.read_bytes()
    normalize=lambda x:re.sub(rb'/\* source line [0-9]+ \*/',b'/* source line */',x)
    same=raw==expected or (allow_line_shift and expected is not None and normalize(raw)==normalize(expected))
    ok=(not p.stdout and ((p.returncode==0 and not p.stderr and same) if diag is None else (p.returncode==2 and p.stderr==diag and raw==b'KEEP\n')))
    if ok and diag is None and allow_line_shift:
        program=dst.with_suffix('.exe')
        c=subprocess.run(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O0','-I',str(ROOT/'bootstrap/user_runtime'),str(dst),'-o',str(program)],capture_output=True,timeout=30)
        if c.returncode==0:
            r=subprocess.run([str(program)],capture_output=True,timeout=5)
            ok=r.returncode==0 and r.stdout==b'42\n' and not r.stderr
        else:ok=False
    rows.append(dict(case=name,bytes=combined_bytes if combined_bytes is not None else src.stat().st_size,exit=p.returncode,stderr=p.stderr.decode(errors='replace'),seconds=elapsed,output_sha256=hashlib.sha256(raw).hexdigest(),passed=ok))
    print(name,ok,round(elapsed,3),flush=True)
    out.write_text(json.dumps(rows,indent=2)+'\n')
with tempfile.TemporaryDirectory(prefix='idiom-capacity-') as td:
    w=Path(td); src=w/'main.idiom'; dst=w/'out.c'; ref=w/'ref.c'
    hello=(ROOT/'examples/positive/01_hello.idiom').read_bytes();src.write_bytes(hello)
    p,_=call(parent,src,ref);assert p.returncode==0 and not p.stdout and not p.stderr
    expected=ref.read_bytes(); size_error=b'IDIOM-S1|S1-LIM001|0|0\n'
    for n in (old-1,old,old+1,new-1,new,new+1):
        src.write_bytes(pad(hello,n))
        check('single-file '+str(n),src,dst,expected, None if n<=new else size_error)
    src.write_bytes(pad(hello,old+1));check('old native rejects new-sized input',src,dst,diag=size_error,binary=parent)
    src.write_bytes(pad(hello,new+1)[:-1]+b'\r');check('size before encoding',src,dst,diag=size_error)
    src.write_bytes(pad(hello,new)[:-1]+b'\r');check('CR at new byte boundary',src,dst,diag=b'IDIOM-S1|S1-FMT001|0|0\n')
    src.write_bytes(pad(hello,new)[:-1]+b'\xff');check('invalid UTF-8 at new byte boundary',src,dst,diag=b'IDIOM-S1|S1-ENC001|0|0\n')
    base=b'module Root contains\n    import answer from Lib\n    routine main of type action implements\n        show answer taking 1\n'
    lib=b'module Lib contains\n    export answer\n    routine answer of type calculation taking n of type integer giving back integer implements\n        give back n plus 41\n'
    dep=w/'Lib.idiom';src.write_bytes(base);dep.write_bytes(lib)
    p,_=call(parent,src,ref);assert p.returncode==0 and not p.stdout and not p.stderr, p.stderr
    expected=ref.read_bytes()
    for n in (old+1,new,new+1):
        dep.write_bytes(pad(lib,n-len(base)))
        # Module assembly removes import/export lines, so exact raw cap is representable here.
        check('combined raw module bytes '+str(n),src,dst,expected,None if n<=new else b'IDIOM-S1|E3-LIM001|0|0\n',allow_line_shift=True,combined_bytes=n)
    # Token limit is separate and deliberately remains unchanged.
    src.write_bytes(b'module TokenLimit contains\n    routine main of type action implements\n'+b'        show 1\n'*66000)
    check('token budget unchanged',src,dst,diag=b'IDIOM-S1|S1-LIM002|0|0\n')
print(sum(r['passed'] for r in rows),'/',len(rows),'passed',flush=True)
assert all(r['passed'] for r in rows)
