#!/usr/bin/env python3
"""Bounded N11 read-only recovery snapshots, exact cleanup and rejection tests."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);here=Path(__file__).resolve().parent;root=here.parents[1];compiler=a.compiler.resolve();rows=[]
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
def run(cmd,rc=0):
 q=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=180,env=env);assert q.returncode==rc,(cmd,q.returncode,q.stdout[-500:],q.stderr[-1000:]);return q
def record(name,fn):
 row={'case':name,'pass':False}
 try:row.update(fn() or {});row['pass']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(name,'PASS' if row['pass'] else row['error'],flush=True)
def positive(name,text,expected):
 source=a.output/(name+'.idiom');source.write_text(text);c=a.output/(name+'.c');strict=a.output/(name+'-strict.c');report=a.output/(name+'.json')
 run([compiler,'emit',source,c]);run([compiler,'emit','--ownership-required',source,strict]);assert c.read_bytes()==strict.read_bytes();run([compiler,'semantic','--ownership-required',source,report]);j=json.loads(report.read_text());g=j['operation_cfg']
 scopes={v['binding']:v['scope'] for v in g['resource_binding_provenance']};reads=[x['resource_operation'] for x in j['expressions'] if x.get('resource_operation',{}).get('kind')=='byte'];assert reads and all(r['scope']==scopes[r['source_binding']] for r in reads)
 forced=a.output/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for cc in ['gcc','clang']:
  for mode in ['normal','sanitizer','forced']:
   dst=a.output/(name+'-'+cc+'-'+mode);opts=['-O2'] if mode=='normal' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,forced if mode=='forced' else c,'-o',dst]);q=run([dst]);assert q.stdout==expected and not q.stderr,(q.stdout,q.stderr,expected);dst.unlink()
 return {'execution_lanes':6,'canonical_snapshot_reads':len(reads)}
managed=(here/'managed.idiom').read_text();scalar=(here/'scalar.idiom').read_text()
record('managed',lambda:positive('managed',managed,'41\nrecovered\n41\n41\n41\ndispose\n41\ndone\n'))
record('scalar',lambda:positive('scalar',scalar,'41\n41\n41\ndone\n'))
record('mutable-owner',lambda:positive('mutable-owner',scalar.replace('create owner of type resource','create mutable owner of type resource'),'41\n41\n41\ndone\n'))
# Nested handler: rethrow into an enclosing ordinary attempt without losing the resource.
nested=scalar.replace('                raise Fault taking "inner"','                attempt\n                    raise Fault taking "inner"\n                recover taking inner_err of type Fault then\n                    show read resource payload at owner\n                    raise Fault taking "outer"')
record('nested',lambda:positive('nested',nested,'41\n41\n41\n41\ndone\n'))
negative={
 'closed':scalar.replace('            attempt','            show read resource close at owner\n            attempt',1),
 'moved':scalar.replace('            attempt','            create moved_owner of type resource Meter set to read resource move at owner\n            attempt',1),
 'cross-frame-close':scalar.replace('                show read resource payload at owner','                show read resource close at owner',1),
 'cross-frame-move':scalar.replace('                show read resource payload at owner','                create moved_owner of type resource Meter set to read resource move at owner',1),
 'nested-resource-frame':scalar.replace('                raise Fault taking "inner"','                resources\n                    show read resource payload at owner\n                    raise Fault taking "inner"'),
 'dead-scope':scalar.replace('            show read resource payload at owner\n        show "done"','        show read resource payload at owner\n        show "done"')}
for name,text in negative.items():
 def reject(name=name,text=text):
  source=a.output/(name+'.idiom');source.write_text(text);dst=a.output/(name+'.c');dst.write_text('KEEP\n')
  for opts in ([],['--ownership-required']):
   q=run([compiler,'emit',*opts,source,dst],2);assert q.stderr and dst.read_text()=='KEEP\n'
  return {'negative_admission_lanes':2}
 record(name,reject)
summary={'cases':len(rows),'passed':sum(r['pass'] for r in rows),'rows':rows};(a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');raise SystemExit(summary['passed']!=summary['cases'])
