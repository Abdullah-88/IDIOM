#!/usr/bin/env python3
"""Optional engineering tool: measure native frontend, C99 backend and program separately."""
import argparse, hashlib, json, os, re, statistics, subprocess
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('compiler',type=Path);p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--repeats',type=int,default=5);p.add_argument('--cc',choices=['gcc','clang'],default='gcc');p.add_argument('--strict',action='store_true');a=p.parse_args()
if not 1<=a.repeats<=30:p.error('repeats must be 1–30')
root=Path(__file__).resolve().parents[1];compiler=a.compiler.resolve();source=a.source.resolve()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'IDIOM_CC':a.cc,'IDIOM_TIMINGS':'1'}
cmd=[str(compiler),'run',*(['--ownership-required'] if a.strict else []),str(source)]
pattern=re.compile(rb'^idiom timing: (frontend|c99|program) ([0-9]+\.[0-9]{3}) ms status=0$')
rows=[];expected=None
for _ in range(a.repeats):
    r=subprocess.run(cmd,capture_output=True,env=env,timeout=120)
    phases=[]
    for line in r.stderr.splitlines():
        m=pattern.fullmatch(line)
        if not m:raise SystemExit('unexpected native diagnostic: '+line.decode(errors='replace'))
        phases.append((m[1].decode(),float(m[2])))
    if r.returncode or [k for k,v in phases]!=['frontend','c99','program']:raise SystemExit('native execution or phase inventory failed')
    digest=hashlib.sha256(r.stdout).hexdigest()
    if expected is not None and digest!=expected:raise SystemExit('program output changed between repetitions')
    expected=digest;rows.append(dict(phases))
result={'compiler_sha256':hashlib.sha256(compiler.read_bytes()).hexdigest(),'source':source.name,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'c_backend':a.cc,'strict':a.strict,'repeats':a.repeats,'stdout_sha256':expected,'samples_ms':rows,'median_ms':{key:statistics.median(row[key] for row in rows) for key in rows[0]}}
with a.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result['median_ms'],indent=2))
