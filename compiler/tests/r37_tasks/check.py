#!/usr/bin/env python3
"""Mandatory checked-task admission: two native compilers, independent replays."""
import copy,json,os,sys,subprocess,tempfile,resource
from pathlib import Path
from idiom.task_handle_diff import compare as replay_task
from idiom.operation_ownership_diff import compare as replay_access
C=Path(sys.argv[1]).resolve();P=Path(sys.argv[2]).resolve();O=Path(sys.argv[3]);O.mkdir();R=Path(__file__).resolve().parents[2];rows=[];summaries=[]
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def ck(name,ok,detail=None):rows.append(dict(name=name,passed=bool(ok),detail=detail));print('PASS' if ok else 'FAIL',name,flush=True)
def run(args,**kw):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=90,**kw)
def desc(p):return dict(exit=p.returncode,out=p.stdout.decode(),err=p.stderr.decode())
pre='module TaskProbe contains\n    routine worker of type calculation taking n of type integer giving back integer implements\n        give back n\n    routine main of type action implements\n        attempt\n';create='            create ticket of type task handle set to start task worker taking 7\n';join='            join task ticket\n';recover='        recover taking err of type TaskFailure then\n            show message from err\n'
positives={'handles':(R/'tests/e5e/handles.idiom',[((),b'49\n81\ntask cancelled\n')]),'loop_handle':(R/'tests/e5e/loop_handle.idiom',[((),b'5\n')]),'branch_handles':(R/'tests/e6b/branch_handles.idiom',[((),b'49\ndone\n'),(('alternate',),b'50\ndone\n')]),'loop_live':(R/'tests/e6b/loop_live.idiom',[((),b'3\n7\n')]),'throw_branch':(R/'tests/e6b/throw_branch.idiom',[((),b'parent raised\n'),(('alternate',),b'0\ntask cancelled\n')]),'unwind':(R/'tests/e6a/unwind_handles.idiom',[((),b'unwind\n')]),'qualified':(R/'tests/e5e/task_modules/main.idiom',[((),b'42\n')])}
worker_failure='module CheckedFailure contains\n    issue BadWorker carries\n        property message of type string\n    routine worker of type calculation taking n of type integer giving back integer implements\n        if n is 0 then\n            raise BadWorker taking "worker failed"\n        give back n\n    routine main of type action implements\n        attempt\n            create ticket of type task handle set to start task worker taking 0\n            join task ticket\n        recover taking err of type TaskFailure then\n            show message from err\n        show "done"\n'
# Separate protected scopes execute a fresh checked binding each loop iteration;
# repeated joins and absence of leaks are checked with an optimized/sanitized app.
stress=(R/'tests/e5e/loop_handle.idiom').read_text().replace('i less than 5','i less than 600')
negatives={'copy':pre+create+'            create other of type integer set to ticket\n'+join+recover,'double_join':pre+create+join+join+recover,'cancel_after_join':pre+create+join+'            cancel task ticket\n'+recover,'missing_join':pre+create+'            show 1\n'+recover,'conditional_join':pre+create+'            if number of arguments is 0 then\n    '+join+recover,'forged':pre+create+'            join task 42\n'+join+recover,'mixed_legacy':pre+create+'            create other of type integer set to start task worker taking 1\n'+join+recover,'legacy_only':pre+create.replace('task handle','integer')+join+recover,'mixed_file':pre+create+join+recover+'        attempt\n            create inputFile of type FileResource set to read resource open at "/dev/zero"\n            show read resource byte at inputFile\n        recover taking fileErr of type FileResourceFailure then\n            show message from fileErr\n'}
with tempfile.TemporaryDirectory() as d:
 w=Path(d)
 for name,source,cases in [('worker_failure',worker_failure,[((),b'BadWorker: worker failed\ndone\n')]),('stress',stress,[((),b'600\n')])]:
  f=w/(name+'.idiom');f.write_text(source);positives[name]=(f,cases)
 for name,(src,cases) in positives.items():
  old=run([P,'check','--ownership-required',src]);ck(name+' R36 strict fence',old.returncode==2 and not old.stdout and b'E6B-ADM001' in old.stderr,desc(old));
  a=O/(name+'-strict.c');b=O/(name+'-ordinary.c');p=run([C,'emit','--ownership-required',src,a]);ck(name+' strict emit',p.returncode==0 and not p.stdout and not p.stderr,desc(p));q=run([C,'emit',src,b]);ck(name+' ordinary emit parity',q.returncode==0 and a.exists() and b.exists() and a.read_bytes()==b.read_bytes(),desc(q));
  report=O/(name+'-semantic.json');p=run([C,'semantic','--ownership-required',src,report]);ck(name+' strict semantic report',p.returncode==0 and not p.stdout and not p.stderr,desc(p));
  if report.exists():
   x=json.loads(report.read_text())
   try:
    tr=replay_task(x);ar=replay_access(x);summaries.append(dict(name=name,task=tr,ordinary=ar));ck(name+' affine replay',tr['handles']>0 and tr['state_comparisons']>0,tr);ck(name+' operation replay',ar['complete'] and ar['matched_native_acceptance'] and ar['native_states_matched'],{k:v for k,v in ar.items() if k not in ('access_states','state_differences')})
   except (ValueError,AssertionError,KeyError) as e:ck(name+' independent replay',False,str(e))
   if name=='handles':
    for label,mutate in [('state',lambda r:r['handle_flows'][0]['states'][0].update(before_mask=4)),('join',lambda r:r['handle_flows'][0].update(joins=[r['handle_flows'][0]['id']],join=r['handle_flows'][0]['id'])),('scope',lambda r:r['handle_flows'][0].update(scope=-1))]:
     tampered=copy.deepcopy(x);mutate(tampered)
     try:replay_task(tampered)
     except (ValueError,AssertionError,KeyError):ck('tampered '+label+' rejected',True)
     else:ck('tampered '+label+' rejected',False)
  if not a.exists():continue
  for tag,cc,flags in [('optimized','gcc',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
   exe=w/(name+'-'+tag);p=run([cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',a,'-o',exe]);ck(name+' '+tag+' build',p.returncode==0,desc(p))
   if p.returncode==0:
    for i,(args,expected) in enumerate(cases):
     p=run([exe,*args]);ck(name+' '+tag+' run '+str(i),p.returncode==0 and p.stdout==expected and not p.stderr,desc(p))
 for name,text in negatives.items():
  f=w/(name+'.idiom');f.write_text(text);c=w/(name+'.c');c.write_text('KEEP\n');p=run([C,'emit','--ownership-required',f,c]);ck(name+' rejected without clobber',p.returncode==2 and not p.stdout and p.stderr.startswith(b'IDIOM-S1|') and c.read_text()=='KEEP\n',desc(p));
 # Preserve resource ABI signature fence, not part of this capability.
 f=w/'resource-param.idiom';f.write_text('module Unsupported contains\n    routine consume of type action taking fileOwner of type FileResource implements\n        show 1\n    routine main of type action implements\n        show 2\n');c=w/'resource-param.c';c.write_text('KEEP\n');p=run([C,'emit','--ownership-required',f,c]);ck('resource signature still rejected',p.returncode==2 and b'E6R-T002' in p.stderr and c.read_text()=='KEEP\n',desc(p))
(O/'results.json').write_text(json.dumps(rows,indent=2)+'\n');(O/'replays.json').write_text(json.dumps(summaries,indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
