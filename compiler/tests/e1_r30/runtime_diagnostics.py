#!/usr/bin/env python3
"""Exact exit/stdout/stderr contracts for the historical runtime traps."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]);env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')};env.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
for family in ('traps','s03traps','s043traps'):
 for name,e in json.loads((R/'examples'/family/'EXPECTED.json').read_text()).items():
  with tempfile.TemporaryDirectory(prefix='idiom-r30-trap-') as td:
   w=Path(td)
   for file,data in e.get('binary_files',{}).items():(w/file).write_bytes(bytes(data))
   p=subprocess.run([str(C),'run',str(R/name)],cwd=w,env=env,capture_output=True,text=True,timeout=60)
   expected=[e['exit_code'],'',e['stderr']];observed=[p.returncode,p.stdout,p.stderr];passed=observed==expected
   rows.append(dict(case=name,passed=passed,expected=expected,observed=observed));print(name,passed,flush=True)
O.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(sum(x['passed'] for x in rows),len(rows));raise SystemExit(not all(x['passed'] for x in rows))
