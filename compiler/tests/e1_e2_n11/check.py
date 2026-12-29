#!/usr/bin/env python3
"""Focused cross-frame custom close, namespace source columns."""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parents[2];exe=a.compiler.resolve();rows=[]
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'IDIOM_MODULE_DIAGNOSTICS':'1','ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
def run(cmd,rc=0):
 q=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,env=env,timeout=180);assert q.returncode==rc,(str(cmd),q.returncode,q.stdout[-1000:],q.stderr[-1000:]);return q
def record(name,fn):
 row={'case':name,'pass':False}
 try:row.update(fn() or {});row['pass']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(name,'PASS' if row['pass'] else row['error'],flush=True)
scalar=(root/'tests/e6_n11_recovery/scalar.idiom').read_text()
managed=(root/'tests/e6_n11_recovery/managed.idiom').read_text()
close=scalar.replace('                show read resource payload at owner\n            show read resource payload at owner','                show read resource close at owner')
managed_close=managed.replace('            create after_handler of type Detail set to read resource payload at owner\n            show code from after_handler','').replace('                show item at index 0 in words from snap','                show read resource close at owner\n                show item at index 0 in words from snap')
protected=scalar.replace('                raise Fault taking "inner"','                show read resource close at owner\n                raise Fault taking "inner"').replace('                show read resource payload at owner\n            show read resource payload at owner','                show "recovered"')
both=scalar.replace('                raise Fault taking "inner"','                if true then\n                    show read resource close at owner\n                otherwise\n                    raise Fault taking "inner"').replace('                show read resource payload at owner\n            show read resource payload at owner','                show read resource close at owner')
# This variant creates a join of live and closed, without subsequent accesses.
conditional=scalar.replace('                raise Fault taking "inner"','                if false then\n                    show read resource close at owner\n                otherwise\n                    raise Fault taking "inner"').replace('                show read resource payload at owner\n            show read resource payload at owner','                show "recovered"')
def positive(name,text,expected):
 s=a.output/(name+'.idiom');s.write_text(text);c=a.output/(name+'.c');strict=a.output/(name+'-strict.c');j=a.output/(name+'.json')
 run([exe,'emit',s,c]);run([exe,'emit','--ownership-required',s,strict]);assert c.read_bytes()==strict.read_bytes()
 run([exe,'semantic','--ownership-required',s,j]);report=json.loads(j.read_text());g=report['operation_cfg'];scopes={v['binding']:v['scope'] for v in g['resource_binding_provenance']};closes=[e['resource_operation'] for e in report['expressions'] if e.get('resource_operation',{}).get('kind')=='close'];assert closes and all(x['scope']==scopes[x['source_binding']] for x in closes),closes
 forced=a.output/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for cc in ('gcc','clang'):
  for mode in ('normal','sanitizer','forced'):
   binary=a.output/(name+'-'+cc+'-'+mode);opts=['-O2'] if mode=='normal' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,forced if mode=='forced' else c,'-o',binary]);q=run([binary]);assert q.stdout==expected and not q.stderr,(q.stdout,q.stderr,expected);binary.unlink()
 return {'execution_lanes':6,'close_operations':len(closes)}
for name,source,expected in [('handler-close',close,'41\n0\ndone\n'),('managed-handler-close',managed_close,'41\nrecovered\n41\ndispose\n41\n0\n41\ndone\n'),('protected-close-raise',protected,'41\n0\nrecovered\ndone\n'),('both-paths-close',both,'41\n0\ndone\n'),('conditional-close-live-join',conditional,'recovered\n41\ndone\n')]:
 record(name,lambda name=name,source=source,expected=expected:positive(name,source,expected))
record('mutable-owner-close',lambda:positive('mutable-owner-close',close.replace('create owner of type resource','create mutable owner of type resource'),'41\n0\ndone\n'))
negative={
 'read-after-handler-close':close.replace('        show "done"','            show read resource payload at owner\n        show "done"'),
 'double-close':close.replace('        show "done"','            show read resource close at owner\n        show "done"'),
 'read-after-conditional-close':conditional.replace('        show "done"','            show read resource payload at owner\n        show "done"'),
 'close-across-lexical-frame':close.replace('                show read resource close at owner','                resources\n                    show read resource close at owner'),
 'close-moved-owner':close.replace('            attempt','            create moved_owner of type resource Meter set to read resource move at owner\n            attempt'),
}
def reject(name,text):
 s=a.output/(name+'.idiom');s.write_text(text);dst=a.output/(name+'.c');dst.write_text('KEEP\n')
 for opts in ([],['--ownership-required']):
  q=run([exe,'emit',*opts,s,dst],2);assert q.stderr and dst.read_text()=='KEEP\n'
 return {'negative_lanes':2}
for name,text in negative.items():record(name,lambda name=name,text=text:reject(name,text))
lib='module Library contains\n    export increment\n    routine increment of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n'
(a.output/'Library.idiom').write_text(lib)
client='module App contains\n    import increment from Library as Math\n    routine main of type action implements\n        show increment from Math taking 41\n'
def colcheck(name,text,code,word):
 s=a.output/(name+'.idiom');s.write_text(text);dst=a.output/(name+'.c');dst.write_text('KEEP\n');q=run([exe,'emit',s,dst],2);line=[(i+1,l) for i,l in enumerate(text.splitlines()) if word in l and l.strip().startswith(('show','create'))][0];col=line[1].index(word)+1;expected=f'IDIOM-S1|{code}|{line[0]}|{col}'
 assert q.stderr.splitlines()[0]==expected and dst.read_text()=='KEEP\n',(q.stderr,expected)
 return {'diagnostic':expected}
for name,text,code,word in [('unknown-qualifier-column',client.replace('from Math taking','from Unknown taking'),'E3-MOD011','increment'),('qualified-declaration-column',client.replace('show increment from Math taking 41','create increment from Math of type integer set to 41'),'E3C-NS002','increment'),('namespace-binding-column',client.replace('show increment from Math taking 41','create Math of type integer set to 41'),'E3-MOD011','Math')]:record(name,lambda name=name,text=text,code=code,word=word:colcheck(name,text,code,word))
# Symbolic optional probes are now exercised as positives in tests/e2_structural_candidate/check.py.
(a.output/'summary.json').write_text(json.dumps({'cases':len(rows),'passed':sum(r['pass'] for r in rows),'rows':rows},indent=2)+'\n');raise SystemExit(not all(r['pass'] for r in rows))
