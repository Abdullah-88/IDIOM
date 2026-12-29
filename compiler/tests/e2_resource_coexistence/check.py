#!/usr/bin/env python3
"""Bounded coexistence of resource-free generic specialization and checked resource scopes."""
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
rows=[]
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=180,env=env);return p

def check(name,fn):
 row={'name':name,'passed':False}
 try:row.update(fn());row['passed']=True
 except Exception as e:row['error']=repr(e)
 rows.append(row);print(row,flush=True);(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
def ok(cmd):
 p=run(cmd);assert p.returncode==0 and not p.stderr,(cmd,p.returncode,p.stdout[-500:],p.stderr[-500:]);return p
wrap='''    routine wrap of type calculation generic over T taking value of type T giving back optional T implements
        give back present of T taking value
'''
match='''        create result of type optional integer set to wrap taking 41
        match result with
            when present of integer as n then
                show n
            when absent of integer then
                show "absent"
'''
def integrate(text):return text.replace('    routine main of type action implements\n',wrap+'    routine main of type action implements\n'+match)
def positive(name,src_text,expected,extra=None):
 src=out/(name+'.idiom');src.write_text(src_text);c=out/(name+'.c');strict=out/(name+'-strict.c');j=out/(name+'.json')
 ok([exe,'emit',src,c]);ok([exe,'emit','--ownership-required',src,strict]);assert c.read_bytes()==strict.read_bytes()
 ok([exe,'semantic','--ownership-required',src,j]);g=json.loads(j.read_text())['operation_cfg'];assert g['resource_cleanup_edges'] and g['resource_cleanup_vectors'];generated=c.read_text();assert 'idiom_issue_resource_exact' in generated
 if 'create mutable owner' in src_text:assert 'idiom_issue_resource_exact_owner_sites(' in generated
 forced=out/(name+'-forced.c');forced.write_text(generated.replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for cc in ('gcc','clang'):
  for lane in ('optimized','sanitizer','forced'):
   binary=out/(name+'-'+cc+'-'+lane);opts=['-O2'] if lane=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];ok([cc,*flags,*opts,*(extra or []),forced if lane=='forced' else c,'-o',binary]);p=ok([binary]);assert p.stdout==expected,(p.stdout,expected);binary.unlink()
 return {'execution_lanes':6,'resource_vectors':len(g['resource_cleanup_vectors'])}
def negative(name,src_text):
 src=out/(name+'.idiom');src.write_text(src_text);c=out/(name+'.c');c.write_text('KEEP\n')
 errors=[]
 for mode in ([],['--ownership-required']):
  p=run([exe,'emit',*mode,src,c]);assert p.returncode==2 and p.stderr and c.read_text()=='KEEP\n',(p.returncode,p.stderr);errors.append(p.stderr.strip())
 return {'rejections':errors}
scalar=(root/'tests/e6_owner_cells/native_scalar.idiom').read_text();managed=(root/'tests/e6_n11_recovery/managed.idiom').read_text();fault=(root/'tests/e6_owner_cells/native_fault.idiom').read_text();promotion=(root/'tests/e6_native_promotion/managed.idiom').read_text();transfer=(root/'tests/e6_native_managed/transfer_multihop.idiom').read_text()
positive_cases={
 'mutable':(integrate(scalar),'41\n10\n20\n20\n30\n30\n0\n40\n40\ndone\n'),
 'managed':(integrate(managed),'41\n41\nrecovered\n41\n41\n41\ndispose\n41\ndone\n'),
 'promotion':(integrate(promotion),'41\nconstruct\nconstruct\n0\n41\n41\nparent done\ndispose\n41\n41\ndispose\n55\n55\ndone\n'),
 'fault':(integrate(fault),'41\nrolled back\n10\n10\n10\ndone\n'),
}
for name,(src_text,expected) in positive_cases.items():check(name,lambda n=name,s=src_text,e=expected:positive(n,s,e,['-DFAIL_AT=1','-include',root/'tests/e6_owner_cells/fault.h'] if n=='fault' else None))
# A generic call is ordinary value computation; a resource owner never becomes a template argument.
inside=integrate(scalar).replace('        resources\n','        resources\n            create ordinary of type optional integer set to wrap taking 5\n            match ordinary with\n                when present of integer as m then\n                    show m\n                when absent of integer then\n                    show "absent"\n',1)
check('generic-call-inside-scope',lambda:positive('generic-call-inside-scope',inside,'41\n5\n10\n20\n20\n30\n30\n0\n40\n40\ndone\n'))
neg={
 'copy-owner':integrate(scalar).replace('            set owner to read resource open Meter at 20','            create other of type resource Meter set to owner'),
 'use-after-close':integrate(scalar).replace('                set owner to read resource open Meter at 40','                show read resource payload at owner'),
 'resource-template-argument':integrate(scalar).replace('            set owner to read resource open Meter at 20','            create other of type optional integer set to wrap taking owner'),
 'resource-generic-body':scalar.replace('    routine main', '    routine unsafe of type calculation generic over T taking input of type T giving back T implements\n        resources\n            create hidden of type resource Meter set to read resource open Meter at 1\n        give back input\n    routine main'),
 'bad-generic-body':integrate(scalar).replace('give back present of T taking value','give back present of T taking 42'),
}
for name,s in neg.items():check(name,lambda n=name,s=s:negative(n,s))
raise SystemExit(not all(r['passed'] for r in rows))
