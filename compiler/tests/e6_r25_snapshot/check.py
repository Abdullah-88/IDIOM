#!/usr/bin/env python3
"""R25 native snapshot CFG and pure-loop admission (Python is test oracle only)."""
import argparse,json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; F=Path(__file__).resolve().parent
sys.path.insert(0,str(R))
from idiom.operation_ownership_diff import compare
from idiom.e6b_completion_screen import validate_graph
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('baseline',type=Path);p.add_argument('output',type=Path);p.add_argument('--reduced',action='store_true');a=p.parse_args();C=a.compiler.resolve();B=a.baseline.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'); rows=[]
def run(*cmd):
 try:
  q=subprocess.run(list(map(str,cmd)),env=E,capture_output=True,text=True,timeout=120);return [q.returncode,q.stdout,q.stderr]
 except subprocess.TimeoutExpired:return [124,'','timeout']
def record(n,ok,detail=None):
 rows.append(dict(case=n,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if ok else 'FAIL', '' if ok else str(detail)[:1200],flush=True)
positives={'empty':'9\n','mutate':'1\n2\n3\n6\n','nested':'6\n','moved-iterator':'first\nsecond\n2\n','managed':'first\n5\nsecond\n7\n','pure':'15\n','shadow':'7\n','reset':'4\n8\n0\n'}
for n,want in positives.items():
 f=F/(n+'.idiom'); c=O/(n+'.c');strict=O/(n+'-strict.c');old=O/(n+'-old.c');report=O/(n+'.json')
 old_strict=run(B,'check','--ownership-required',f);record(n+' R24 strict rejection',old_strict[0]==2 and ('S0-P004' if n=='pure' else 'E6B-ADM001') in old_strict[2],old_strict)
 q=run(B,'emit',f,old);record(n+' R24 ordinary baseline',q[0]==(2 if n=='pure' else 0),q)
 q=run(C,'emit',f,c);record(n+' ordinary emit',q[0]==0,q)
 r=run(C,'emit','--ownership-required',f,strict);record(n+' strict parity',r[0]==0 and c.exists() and strict.read_bytes()==c.read_bytes() and (n=='pure' or old.exists() and old.read_bytes()==c.read_bytes()),r)
 if r[0]:continue
 q=run(C,'semantic','--ownership-required',f,report)
 try:
  assert q[0]==0,q
  j=json.loads(report.read_text());assert j['operation_cfg']['ordinary_gate'];g=validate_graph(j);v=compare(j)
  (O/(n+'-replay.json')).write_text(json.dumps(v,indent=2)+'\n');assert v['complete'] and v['native_states_matched'] and not v['violations'],v
  snaps=j['operation_cfg']['snapshot_entries'];assert len(snaps)==(2 if n in ('nested','shadow') else 1)
  assert all(sum(e['to']==s['id'] for e in j['operation_cfg']['edges'])>=1 for s in snaps)
  record(n+' independent CFG and state replay',True,{'snapshots':len(snaps),'state_comparisons':v['state_comparisons'],'vertices':g['vertices']})
 except Exception as exc:record(n+' independent CFG and state replay',False,repr(exc))
 lanes=[('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]
 if a.reduced:lanes=[lanes[0]]
 for lane,cc,flags in lanes:
  binary=O/(n+'-'+lane);q=run(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*flags,'-I',R/'bootstrap/user_runtime',strict,'-o',binary);record(n+' '+lane+' build',q[0]==0,q)
  if q[0]==0:q=run(binary);record(n+' '+lane+' execution',q==[0,want,''],q)
 if n=='managed' and not a.reduced:
  forced=O/'managed-forced.c';forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
  binary=O/'managed-forced';q=run('clang','-std=c99','-pedantic-errors','-pthread','-O1','-fsanitize=address,undefined','-I',R/'bootstrap/user_runtime',forced,'-o',binary);record('managed forced GC build',q[0]==0,q)
  if q[0]==0:q=run(binary);record('managed forced GC execution',q==[0,want,''],q)
for n,diag in [('use-after-move','S0-T013'),('moved-source','S0-T013'),('outer-move','S0-T014'),('hidden-io','S0-P004')]:
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,F/(n+'.idiom'),c);record(n+' '+mode+' rejected',q[0]==2 and diag in q[2] and c.read_text()=='KEEP\n',q)
for name,src in [('resource-iterator',R/'tests/e6_resource_flow/unsupported_loop_bad.idiom'),('multi-handler',R/'tests/e6b_cells/multi_handler.idiom'),('task-handle',R/'tests/e6b/branch_handles.idiom')]:
 c=O/(name+'.c');c.write_text('KEEP\n');q=run(C,'emit','--ownership-required',src,c);record(name+' unsupported fence',q[0]==2 and 'E6B-ADM001' in q[2] and c.read_text()=='KEEP\n',q)
# New iterator bindings must count toward the same routine-local limit.
for count in (63,64):
 src=O/f'budget-{count}.idiom';src.write_text('module Budget contains\n    routine main of type action implements\n        create vals of type list of integer set to list of integer containing 1\n'+''.join(f'        create x{i} of type integer set to {i}\n' for i in range(count-1))+'        for every n of type integer in vals loop\n            show n\n');q=run(C,'check','--ownership-required',src);record(f'budget {count+1} total bindings',q[0]==0 if count==63 else q[0]==2 and 'E6B-ADM002' in q[2],q)
print(sum(x['passed'] for x in rows),'/',len(rows),flush=True);raise SystemExit(not all(x['passed'] for x in rows))
