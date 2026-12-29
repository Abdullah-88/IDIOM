#!/usr/bin/env python3
"""Verify non-template field ownership across generic elaboration; strict CFG replay."""
import argparse,json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root));sys.path.insert(0,str(root/'tests/e6_n3'))
from replay import replay
from idiom.e6b_completion_screen import validate_graph
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--concrete-only',action='store_true');a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True);compiler=a.compiler.resolve()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
wrap='''    routine wrap of type calculation generic over T taking value of type T giving back optional T implements
        give back present of T taking value
'''
opt='''        create result of type optional integer set to wrap taking 41
        match result with
            when present of integer as n then
                show n
            when absent of integer then
                show "absent"
'''
if a.concrete_only: wrap='';opt=opt.replace('wrap taking 41','present of integer taking 41')
def fixture(name):return (root/'tests/e6_n3'/f'{name}.idiom').read_text()
def combine(s):return s.replace('    routine main of type action implements\n',wrap+'    routine main of type action implements\n'+opt,1)
def run(args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180)
def ok(args):
 q=run(args);assert q.returncode==0 and not q.stderr,(q.returncode,q.stdout[-500:],q.stderr[-500:]);return q
rows=[]
def record(name,f):
 row={'case':name,'passed':False}
 try:row.update(f());row['passed']=True
 except Exception as exc:row['error']=repr(exc)
 rows.append(row);print(row,flush=True);(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def positive(name,s,want):
 src=out/(name+'.idiom');src.write_text(s);c=out/(name+'.c');strict=out/(name+'-strict.c');rep=out/(name+'.json')
 ok([compiler,'emit',src,c]);ok([compiler,'emit','--ownership-required',src,strict]);assert c.read_bytes()==strict.read_bytes()
 ok([compiler,'semantic','--ownership-required',src,rep]);j=json.loads(rep.read_text());validate_graph(j);r=replay(j);assert r['field_states']>0
 for cc,opts in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'])]:
  b=out/(name+'-'+cc);ok([cc,*flags,*opts,c,'-o',b]);z=ok([b]);assert z.stdout==want,(z.stdout,want);b.unlink()
 return {**r,'execution_lanes':2}
def negative(name,s,code):
 src=out/(name+'.idiom');src.write_text(s);c=out/(name+'.c');c.write_text('KEEP\n');errors=[]
 for mode in ([],['--ownership-required']):
  q=run([compiler,'emit',*mode,src,c]);assert q.returncode==2 and code in q.stderr and c.read_text()=='KEEP\n',(q.returncode,q.stderr);errors.append(q.stderr.strip())
 return {'diagnostics':errors}
for name,expected in {'partial_restore':'partial restored','shadowed_paths':'shadowed paths','disjoint_loans':'disjoint loans','branch_restore':'branch restored','loop_restore':'loop restored','partial_exception':'partial recovered','failed_restore_recover':'failed restore recovered'}.items():record(name,lambda n=name,e=expected:positive(n,combine(fixture(n)),f'41\n{e}\n'))
for name,code in {'double_move':'E6B-OWN001','use_after_move':'E6B-OWN001','borrow_moved_bad':'E6B-OWN001','same_exclusive_bad':'E6B-LOAN001','exception_read_bad':'E6B-OWN001','unsupported_unit':'E6B-PATH001'}.items():record(name,lambda n=name,c=code:negative(n,combine(fixture(n)),c))
if not a.concrete_only:
 bad=combine(fixture('partial_restore')).replace('    routine inspect of type action','    routine unsafe of type calculation generic over T taking input of type T giving back T implements\n        create mutable value of type T set to input\n        give back move value\n    routine inspect of type action')
 record('ownership-in-template',lambda:negative('ownership-in-template',bad,'E6B-PATH001'))
raise SystemExit(not all(r['passed'] for r in rows))
