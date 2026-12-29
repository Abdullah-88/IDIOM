"""Development regression; projector is built from a previous validated compiler profile."""
from pathlib import Path
import argparse,json,subprocess,tempfile,hashlib
from idiom.checked_effects import analyze
from idiom.__main__ import ROOT
p=argparse.ArgumentParser(description='Compare native E6A reports and prior source-AST effect experiment');p.add_argument('--gcc',type=Path,required=True);p.add_argument('--clang',type=Path,required=True);p.add_argument('--projector',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args();rows=[]
fixtures=['tests/e5d/effects.idiom','tests/e6a/recursive.idiom','tests/e6a/nested.idiom','tests/e6a/escaping.idiom','tests/e6a/loops.idiom','tests/e1b/scorecard.idiom','tests/e6a/system_effects.idiom','tests/e5e/handles.idiom','tests/e5e/loop_handle.idiom','tests/e6a/unwind_handles.idiom','tests/e5d/tasks.idiom','tests/e5e/record_issue.idiom','tests/e5e/record_generic.idiom','tests/e5e/separate/main.idiom','tests/e5e/task_modules/main.idiom','tests/e3/shop/src/main.idiom','tests/e2/aggregate_payload.idiom']
with tempfile.TemporaryDirectory() as td:
 d=Path(td)
 for i,f in enumerate(fixtures):
  src=ROOT/f;a=d/f'{i}-gcc.json';b=d/f'{i}-clang.json';q=subprocess.run([args.gcc.resolve(),'semantic',src,a],capture_output=True,timeout=40);p=subprocess.run([args.clang.resolve(),'semantic',src,b],capture_output=True,timeout=40)
  ok=q.returncode==p.returncode==0 and not q.stderr and not p.stderr and a.read_bytes()==b.read_bytes()
  rows.append(dict(case=f+' compiler report equality',passed=ok,gcc_rc=q.returncode,clang_rc=p.returncode,gcc_stderr=q.stderr.decode(),clang_stderr=p.stderr.decode()))
  if i<12 and ok:
   s=subprocess.run([args.projector.resolve(),src],capture_output=True,timeout=30)
   ref=analyze(json.loads(s.stdout));expected={r['routine']:sorted(r['escaping_recoverable_issues']) for r in ref['routines']};actual={r['name']:sorted(r['escaping_issues']) for r in json.loads(a.read_text())['routines']}
   rows.append(dict(case=f+' independent source-AST effects',passed=actual==expected,actual=actual,expected=expected))
  print(f,ok,flush=True)
args.output.write_text(json.dumps(rows,indent=2)+'\n');print('checks',sum(r['passed'] for r in rows),'/',len(rows),flush=True)
assert all(r['passed'] for r in rows)
