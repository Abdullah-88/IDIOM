#!/usr/bin/env python3
"""Verify native report links, ordering, duplicate handling and admission fence."""
import os, sys, subprocess, json
from pathlib import Path
here=Path(__file__).resolve().parent; root=here.parents[1]
exe=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
rows=[]
def run(*args):return subprocess.run([str(exe),*map(str,args)],env=env,capture_output=True,timeout=120)
def check(name,fn):
    try:fn();rows.append({'case':name,'passed':True});print(name,'PASS',flush=True)
    except Exception as e:rows.append({'case':name,'passed':False,'error':repr(e)});print(name,'FAIL',repr(e),flush=True)
def report(src,name):
    p=out/(name+'.json');z=run('semantic','--resource-signatures',src,p);assert z.returncode==0,(z.returncode,z.stdout,z.stderr);j=json.loads(p.read_text());assert j['format']=='IDIOM-RESOURCE-SIGNATURE-PLAN-1' and not j['executable_admission'] and j['call_plan_version']==1;return j
j=report(here/'plan.idiom','plan');r={x['name']:x for x in j['routines']}; byid={x['routine']:x for x in j['routines']};calls=j['calls'];
def links():
    assert len(calls)==6,calls
    for c in calls:
        assert c['caller'] in byid and c['callee'] in byid and c['call']>0 and not c['ownership_verified']
        assert c['parameter_count']==len(c['arguments']) and c['argument_count']==len(c['argument_order'])
        callee=byid[c['callee']]
        for i,a in enumerate(c['arguments']):
            assert a['ordinal']==i and a['parameter_binding']==callee['parameters'][i]['binding'] and a['parameter_type']==callee['parameters'][i]['type'] and a['mode']==callee['parameters'][i]['mode']
            assert a['argument']==(c['argument_order'][i] if i<c['argument_count'] else -1)
        assert c['phases']==['evaluate-arguments','preflight','commit','callee','cleanup']
        assert c['entry_cleanup_if_live_reverse']==[a['parameter_binding'] for a in reversed(c['arguments']) if a['mode']=='consume-resource']
check('canonical_parameter_and_argument_links',links)
def forward():
    c=next(c for c in calls if c['caller']==r['relay']['routine']);assert c['shape_candidate'];assert c['arguments'][0]['source_binding']==r['relay']['parameters'][0]['binding']
check('parameter_to_parameter_identity',forward)
def locals_and_duplicates():
    c=[c for c in calls if c['caller']==r['main']['routine']];assert len(c)==5
    assert c[0]['shape_candidate'] and not c[1]['shape_candidate'] and not c[2]['shape_candidate']
    first=c[0]['arguments'][0]['source_binding'];other=c[1]['arguments'][1]['source_binding'];assert first>0 and other>0 and first!=other
    assert c[1]['arguments'][0]['source_binding']==first and c[2]['arguments'][0]['source_binding']==other==c[2]['arguments'][1]['source_binding'];assert not c[2]['arguments'][0]['duplicate_source'] and c[2]['arguments'][1]['duplicate_source'];assert all(a['source_type']=='FileResource' for a in c[1]['arguments'])
    assert not c[3]['shape_candidate'] and c[3]['arguments'][0]['source_binding']==-1;assert not c[4]['shape_candidate'] and c[4]['arguments'][0]['source_binding']==-1
check('local_identity_duplicate_unbound_and_wrong_shape',locals_and_duplicates)
def stable():
    a=(out/'plan.json').read_bytes();report(here/'plan.idiom','plan');assert a==(out/'plan.json').read_bytes()
check('stable_projection',stable)
def fence():
    for flags in ([],['--ownership-required']):
        p=out/'reject.c';p.write_text('sentinel');z=run('emit',*flags,here/'plan.idiom',p);assert z.returncode==2 and b'E6R-T002' in z.stdout+z.stderr and p.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
check('ordinary_strict_admission_remains_fenced',fence)
def legacy():
    p=out/'ordinary.idiom';p.write_text('module Ordinary contains\n    routine twice of type calculation taking n of type integer giving back integer implements\n        give back n plus n\n    routine main of type action implements\n        show twice taking 3\n');q=report(p,'ordinary');assert q['calls']==[];z=run('run',p);assert z.returncode==0 and z.stdout==b'6\n',(z.returncode,z.stdout,z.stderr)
check('ordinary_calls_excluded_and_execute',legacy)
def arity_type():
    p=out/'arity.idiom';p.write_text('module BadCalls contains\n    routine consume of type action taking x of type FileResource and k of type integer implements\n        show k\n    routine main of type action implements\n        attempt\n            create wrong of type BufferResource set to read resource open at 1\n            perform consume taking wrong\n            perform consume taking wrong and 2 and 3\n        recover taking failure of type FileResourceFailure then\n            show 0\n');q=report(p,'arity');a,b=q['calls'];assert not a['shape_candidate'] and not b['shape_candidate'];assert a['argument_count']==1 and a['parameter_count']==2 and a['arguments'][1]['argument']==-1;assert b['argument_count']==3 and b['parameter_count']==2;assert a['arguments'][0]['source_type']=='BufferResource'
check('arity_and_nominal_type_mismatch',arity_type)
def shadowed():
    p=out/'shadow.idiom';p.write_text('module ShadowPlan contains\n    routine consume of type action taking x of type FileResource implements\n        show 0\n    routine main of type action implements\n        attempt\n            create owner of type FileResource set to read resource open at "/dev/zero"\n            if true then\n                create owner of type FileResource set to read resource open at "/dev/zero"\n                perform consume taking owner\n            perform consume taking owner\n        recover taking failure of type FileResourceFailure then\n            show 0\n');q=report(p,'shadow');a,b=q['calls'];assert a['shape_candidate'] and b['shape_candidate'];assert a['arguments'][0]['source_binding']>0 and b['arguments'][0]['source_binding']>0 and a['arguments'][0]['source_binding']!=b['arguments'][0]['source_binding']
check('shadowed_source_binding_identity',shadowed)
def imported():
    d=out/'modules';d.mkdir(exist_ok=True)
    for mod in ('Alpha','Beta'):
        (d/(mod+'.idiom')).write_text(f'module {mod} contains\n    export consume\n    routine consume of type action taking f of type FileResource implements\n        show 0\n')
    p=d/'main.idiom';p.write_text('module Main contains\n    import consume from Alpha as A\n    import consume from Beta as B\n    routine main of type action implements\n        attempt\n            create owner of type FileResource set to read resource open at "/dev/zero"\n            perform consume from A taking owner\n            perform consume from B taking owner\n        recover taking failure of type FileResourceFailure then\n            show 0\n');q=report(p,'modules');a,b=q['calls'];assert a['callee']!=b['callee'] and a['arguments'][0]['parameter_binding']!=b['arguments'][0]['parameter_binding'];assert a['arguments'][0]['source_binding']==b['arguments'][0]['source_binding'] and a['shape_candidate'] and b['shape_candidate']
check('module_qualified_callee_and_parameter_identity',imported)
summary={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
