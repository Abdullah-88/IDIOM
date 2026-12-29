#!/usr/bin/env python3
"""Scalar-list interfaces and action calls through the native CLI."""
import argparse,os,subprocess,json,tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
root=Path(__file__).resolve().parents[2];a.output.mkdir(parents=True,exist_ok=True);env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'));rows=[]
for cc in ('gcc','clang'):
    r=subprocess.run([str(a.compiler.resolve()),'run','--separate',str(root/'tests/e3_native_cli/lists/main.idiom')],env=dict(env,IDIOM_CC=cc),capture_output=True,text=True,timeout=180)
    ok=(r.returncode,r.stdout,r.stderr)==(0,'42\nmanaged\n1\n','');rows.append(dict(cc=cc,passed=ok,returncode=r.returncode,stdout=r.stdout,stderr=r.stderr));print(cc,ok,flush=True)
(a.output/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
