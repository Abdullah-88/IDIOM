#!/usr/bin/env python3
"""Checked operation gate, normal/exceptional commit and independent replay."""
import argparse, json, os, subprocess, sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('out',type=Path);a=p.parse_args();C=a.compiler.resolve();P=a.parent.resolve();O=a.out.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from idiom.operation_ownership_diff import compare
from idiom.e6b_completion_screen import validate_graph
env={**os.environ,'IDIOM_STDLIB_DIR':str(R/'stdlib'),'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_R19_TEST':'environment','ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'};rows=[]
def run(*args):
 try:
  r=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,cwd=O,timeout=180);return r.returncode,r.stdout,r.stderr
 except subprocess.TimeoutExpired:return 124,'','timeout'
def record(n,ok,detail=None):
 rows.append(dict(case=n,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if ok else 'FAIL', '' if ok else str(detail)[:500],flush=True)
for name,expected,src,issues in [('primitives','hello\nhello\nenvironment\nenvironment\n0\nprocess failed\nwrite failed\n',R/'tests/e6_r19_checked/primitives.idiom',{'FileReadFailure','FileWriteFailure','ProcessFailure','EnvironmentFailure','ClockFailure'}),('move','caught\n',R/'tests/e6_r19_checked/move.idiom',{'FileReadFailure'}),('calendar',None,R/'tests/e1_e5_r15/calendar.idiom',set())]:
 base=O/(name+'.base.c');c=O/(name+'.c');strict=O/(name+'.strict.c');report=O/(name+'.json')
 r=run(P,'emit',src,base);record(name+'-parent-ordinary',r[0]==0,r)
 r=run(P,'check','--ownership-required',src);record(name+'-parent-strict-reject',r[0]!=0 and ('E6B-ADM001' in r[2] or 'E6B-ADM002' in r[2]),r)
 r=run(C,'emit',src,c);record(name+'-ordinary',r[0]==0,r)
 r=run(C,'emit','--ownership-required',src,strict);record(name+'-strict-parity',r[0]==0 and c.exists() and base.exists() and c.read_bytes()==strict.read_bytes()==base.read_bytes(),r)
 if r[0]:continue
 r=run(C,'semantic','--ownership-required',src,report);record(name+'-semantic',r[0]==0,r)
 if r[0]==0:
  try:
   j=json.loads(report.read_text());v=validate_graph(j);q=compare(j);(O/(name+'-replay.json')).write_text(json.dumps(q,indent=2));ex={e['issue'] for e in j['operation_cfg']['edges'] if e['issue']};record(name+'-replay',q['complete'] and q['native_states_matched'] and not q['violations'] and issues<=ex,dict(graph=v,state_comparisons=q['state_comparisons'],issues=sorted(ex)))
  except Exception as e:record(name+'-replay',False,repr(e))
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'])]:
  exe=O/(name+'-'+cc);r=run(cc,'-std=c99','-pedantic-errors','-pthread','-I',R/'bootstrap/user_runtime',*flags,strict,'-o',exe);record(name+'-'+cc+'-build',r[0]==0,r)
  if r[0]:continue
  r=run(exe)
  if expected is None:
   baseexe=O/(name+'-base-'+cc);rr=run(cc,'-std=c99','-pedantic-errors','-pthread','-I',R/'bootstrap/user_runtime',*flags,base,'-o',baseexe);want=run(baseexe) if rr[0]==0 else rr
  else:want=(0,expected,'')
  record(name+'-'+cc+'-run',r==want and r[0]==0,dict(got=r,want=want))
# A move operand consumes the local before the checked operation; normal-path use is invalid.
text=(R/'tests/e6_r19_checked/move.idiom').read_text().replace('            show valueText\n','            show pathText\n');src=O/'bad.idiom';src.write_text(text);dest=O/'bad.c';dest.write_text('KEEP\n');r=run(C,'emit','--ownership-required',src,dest);record('checked-operand-use-after-move',r[0]!=0 and 'E6B-ADM001' not in r[2] and dest.read_text()=='KEEP\n',r)
# Iterator admission is covered by the R25 suite. Remaining unsupported shapes must not be admitted.
r=run(C,'check','--ownership-required',R/'tests/e6_native_closure/iterator.idiom');record('snapshot-iterator-admitted',r[0]==0,r)
for src in [R/'tests/e6b_cells/multi_handler.idiom',R/'tests/e6b/branch_handles.idiom']:
 r=run(C,'check','--ownership-required',src);record('unsupported-'+src.stem,r[0]!=0 and 'E6B-ADM001' in r[2],r)
print(f'{sum(r["passed"] for r in rows)}/{len(rows)} checks');raise SystemExit(not all(r['passed'] for r in rows))
