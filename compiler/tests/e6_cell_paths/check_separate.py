#!/usr/bin/env python3
"""Private mutable managed owners with exact acquisition schedules inside independently emitted ordinary IDIOM routines."""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from idiom.e3d_separate import build
p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
entry=Path(__file__).resolve().parent/'separate/main.idiom';compiler=a.compiler.resolve();rows=[]
env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
with tempfile.TemporaryDirectory() as d:
    for cc,san,opt in [('gcc',False,'2'),('clang',True,'0')]:
        dest=Path(d)/cc; row={'cc':cc,'sanitizer':san,'optimization':opt,'passed':False}
        try:
            result=build(compiler,entry,dest,None,cc,san,opt)
            q=subprocess.run([dest/'program'],capture_output=True,timeout=90,env=env)
            assert (q.returncode,q.stdout,q.stderr)==(0,b'42\n42\n43\n43\n43\n',b''),(q.returncode,q.stdout,q.stderr)
            assert len(result['stages'])==3
            row.update(passed=True,stages=[x['stage'] for x in result['stages']])
        except Exception as e:row['error']=repr(e)
        rows.append(row);print(row,flush=True)
a.output.write_text(json.dumps({'cases':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows},indent=2)+'\n')
raise SystemExit(not all(r['passed'] for r in rows))
