#!/usr/bin/env python3
"""R35 native planning and generated-caller bridge witness (not source ABI admission)."""
import json,os,re,resource,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
cc=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
rt=ROOT/'bootstrap/user_runtime';env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(args,limit=False):
    return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120,preexec_fn=(lambda:resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))) if limit else None)
def ok(args,expected=None):
    z=run(args);assert z.returncode==0,(args,z.returncode,z.stdout,z.stderr)
    if expected is not None:assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
    return z
def check(name,fn):
    r={'case':name,'passed':False}
    try:r.update(fn() or {});r['passed']=True
    except Exception as e:r['error']=repr(e)
    rows.append(r);print(name,'PASS' if r['passed'] else r['error'],flush=True)
def report(src,name):
    p=out/(name+'.json');ok([cc,'semantic','--resource-signatures',src,p]);j=json.loads(p.read_text());assert j['format']=='IDIOM-RESOURCE-SIGNATURE-PLAN-1' and j['executable_admission'] is False
    ids=[r['routine'] for r in j['routines']];assert all(isinstance(i,int) and i>0 for i in ids) and len(ids)==len(set(ids))
    bindings=[p['binding'] for r in j['routines'] for p in r['parameters']];assert len(bindings)==len(set(bindings)) and all(i>0 for i in bindings)
    return {r['name']:r for r in j['routines']}
def modes(r):return [(p['type'],p['mode']) for p in r['parameters']],(r['result']['type'],r['result']['mode']),r['requires_resource_abi']
def mixed():
    r=report(HERE/'signatures.idiom','signatures')
    assert modes(r['consume'])==([('FileResource','consume-resource'),('string','value'),('BufferResource','consume-resource')],('action','void'),True)
    assert modes(r['publish'])==([('integer','value')],('e6r__Tracked','publish-resource'),True)
    assert modes(r['nested'])==([('list of FileResource','unsupported-nested-resource')],('e2internal_Optional of BufferResource','unsupported-nested-resource'),True)
    assert modes(r['ordinary'])==([('list of integer','value')],('integer','value'),False)
    assert modes(r['main'])==([],('action','void'),False)
    p=out/'signatures.json';original=p.read_bytes();ok([cc,'semantic','--resource-signatures',HERE/'signatures.idiom',p]);assert original==p.read_bytes()
    return {'direct_resource_modes':3,'nested_resource_modes':2,'stable_projection':True}
check('mixed_ordered_signature_modes',mixed)
for name,src,expected in [('parameter',ROOT/'tests/e6_native_resource/argument_escape.idiom','consume-resource'),('result',ROOT/'tests/e6_r34_resource_effects/resource-return-bad.idiom','publish-resource')]:
    def boundary(name=name,src=src,expected=expected):
        r=report(src,name);assert any(p['mode']==expected for v in r.values() for p in v['parameters']+[v['result']]);dest=out/(name+'.c')
        for flags in ([],['--ownership-required']):
            dest.write_text('unchanged');z=run([cc,'emit',*flags,src,dest]);assert z.returncode==2 and b'E6R-T002' in z.stderr+z.stdout and dest.read_text()=='unchanged',(z.returncode,z.stdout,z.stderr)
        return {'ordinary_and_strict_rejected':True}
    check('still_reject_'+name,boundary)
def invalid_source():
    src=out/'invalid.idiom';src.write_text('module Bad contains\n    routine main of type action implements\n        show "unterminated\n');dest=out/'invalid.json';dest.write_text('sentinel');z=run([cc,'semantic','--resource-signatures',src,dest]);assert z.returncode==2 and dest.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
check('malformed_source_no_publication',invalid_source)
def cross_module():
    # Same family spelling in two independent source modules, resolved by
    # the existing namespace projection before the native planner sees it.
    d=out/'modules';d.mkdir(exist_ok=True)
    for mod in ('Alpha','Beta'):
        (d/(mod+'.idiom')).write_text(f'module {mod} contains\n    export inspect\n    export Tracked\n    resource family Tracked\n    routine inspect of type action taking owner of type resource Tracked implements\n        show 0\n')
    (d/'main.idiom').write_text('module Main contains\n    import inspect from Alpha as A\n    import inspect from Beta as B\n    routine main of type action implements\n        show 0\n')
    r=report(d/'main.idiom','modules');vals=[p['type'] for v in r.values() for p in v['parameters'] if p['mode']=='consume-resource'];assert len(vals)==2 and len(set(vals))==2, r
    return {'nominals':sorted(vals)}
check('cross_module_nominal_signature_identity',cross_module)
# The actual native compiler emits a source-level close with an exact cleanup
# schedule. Replace precisely that one call in TEST TOOLING, preserving every
# other byte and the original schedule. This is a lowering witness, not a
# claim that the native compiler supports resource parameters or source calls.
def generated_witness():
    native=out/'native.c';rep=out/'native.json';ok([cc,'emit','--ownership-required',HERE/'native-caller.idiom',native]);ok([cc,'semantic','--ownership-required',HERE/'native-caller.idiom',rep]);j=json.loads(rep.read_text())
    ops=[e for e in j['expressions'] if 'resource_operation' in e];assert {e['resource_operation']['kind'] for e in ops}=={'open','close'}
    site=next(e['id'] for e in ops if e['resource_operation']['kind']=='open');text=native.read_text();matches=re.findall(r'idiom_file_close_result_scoped\((_idiom_t\d+)\)',text);assert len(matches)==1
    original='idiom_file_close_result_scoped('+matches[0]+')';replacement=f'r35_consume({matches[0]}, {site})';assert text.count(original)==1
    helper='''\n#include "idiom_resource_abi.h"\n#ifndef R35_SHARED\n#include "idiom_resource_abi_impl.h"\n#endif\nextern idiom_rabi_status consume_file(uint64_t,uint64_t,int,int64_t *);\nstatic int64_t r35_consume(idiom_file_token token,uint64_t site) {\n    int64_t value=-1;\n    /* No precommit failure edge in the close-only CFG. A status rejection is\n     * a witness failure, not an admitted source-level exceptional path. */\n    if(consume_file(token.ticket,site,idiom_argument_count()>0,&value)!=IDIOM_RABI_OK) idiom_panic("R35 witness preflight rejected");\n    if(value!=0) idiom_panic("R35 witness unexpected byte");\n    return 0;\n}\n'''
    include='#include "idiom_stage0_runtime.h"\n';assert text.count(include)==1
    instrumented=text.replace(original,replacement).replace(include,include+helper);assert instrumented.replace(include+helper,include).replace(replacement,original)==text
    (out/'witness.c').write_text(instrumented)
    flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(rt)]
    lanes=0
    for tool in ('gcc','clang'):
        for shared in (False,True):
            for san in (False,True):
                opts=['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie'] if san else ['-O2'];link=['-no-pie'] if san else []
                src=out/('shared.c' if shared else 'witness.c')
                if shared:src.write_text(instrumented.replace(include,'#include "idiom_shared_runtime.h"\n',1))
                callee=out/'callee.o';exe=out/'app';ok([tool,*flags,*opts,'-c',HERE/'callee.c','-o',callee]);args=[tool,*flags,*opts,*link]
                if shared:
                    runtime=out/'runtime.o';ok([tool,*flags,*opts,'-c',rt/'idiom_shared_runtime.c','-o',runtime]);args+=['-DR35_SHARED',runtime]
                ok([*args,src,callee,'-o',exe]);z=run([exe],True);assert (z.returncode,z.stdout,z.stderr)==(0,b'0\ndone\n',b''),(tool,shared,san,z.returncode,z.stdout,z.stderr)
                z=run([exe,'raise'],True);assert (z.returncode,z.stdout,z.stderr)==(0,b'caught\ndone\n',b''),(tool,shared,san,z.returncode,z.stdout,z.stderr);lanes+=1;exe.unlink()
    for p in out.glob('*.o'):p.unlink()
    return {'lanes':lanes,'normal_exception_runs':2*lanes,'source_abi_admitted':False,'acquisition_site':site}
check('generated_caller_exact_schedule_bridge_witness',generated_witness)
summary={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
