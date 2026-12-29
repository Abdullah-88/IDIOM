#!/usr/bin/env python3
"""Exact source and lexer limits, preservation of rejected output, old-seed comparison."""
import json,os,subprocess,sys,time
from pathlib import Path
compiler,parent,out=map(Path,sys.argv[1:]); compiler=compiler.resolve();parent=None if str(parent)=="-" else parent.resolve();out=out.resolve();out.mkdir()
rows=[]
hello=b'module Capacity contains\n    routine main of type action implements\n        show 42\n'
src=out/'main.idiom';dst=out/'out.c';src.write_bytes(hello)
p=subprocess.run([compiler,src,dst],capture_output=True,timeout=180);assert p.returncode==0,p.stderr
expected=dst.read_bytes()
def check(label,source,binary,diag=None,parse_fail=False):
 src.write_bytes(source);dst.write_bytes(b'KEEP\n');start=time.monotonic();p=subprocess.run([binary,src,dst],capture_output=True,timeout=180);actual=dst.read_bytes()
 if parse_fail:ok=p.returncode==2 and p.stderr.startswith(b'IDIOM-S1|S0-P') and actual==b'KEEP\n'
 elif diag:ok=p.returncode==2 and p.stderr==diag and actual==b'KEEP\n'
 else:ok=p.returncode==0 and not p.stderr and actual==expected
 rows.append(dict(case=label,bytes=len(source),exit=p.returncode,stderr=p.stderr.decode(errors='replace'),seconds=time.monotonic()-start,passed=ok));print(label,ok,p.stderr[:100],flush=True)
 (out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
 return ok
def pad(n):
 q,r=divmod(n-len(hello),1024);return hello+(b'--'+b'x'*1021+b'\n')*q+(b'\n' if r==1 else b'--'+b'x'*(r-2) if r>=2 else b'')
for n in (2097153,4194304,4194305):check('source-'+str(n),pad(n),compiler, b'IDIOM-S1|S1-LIM001|0|0\n' if n>4194304 else None)
if parent is not None:check('old-source-limit',pad(2097153),parent,b'IDIOM-S1|S1-LIM001|0|0\n')
def tokens(n):return b'module Capacity contains\n    '+b'x '*(n-8)+b'\n'
for n in (196609,393216,393217):check('tokens-'+str(n),tokens(n),compiler,b'IDIOM-S1|S1-LIM002|0|0\n' if n>393216 else None,parse_fail=n<=393216)
if parent is not None:check('old-token-limit',tokens(196609),parent,b'IDIOM-S1|S1-LIM002|0|0\n')
assert all(r['passed'] for r in rows),rows
