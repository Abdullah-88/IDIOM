"""Native strict admission regression. Python only orchestrates and checks native results."""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from idiom.operation_ownership_diff import compare

ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(); parser.add_argument('--compiler',required=True,type=Path); parser.add_argument('--parent',required=True,type=Path); parser.add_argument('--output',required=True,type=Path); a=parser.parse_args()
compiler=a.compiler.resolve(); parent=a.parent.resolve(); results=[]
env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime')}
with tempfile.TemporaryDirectory() as tmp:
    w=Path(tmp)
    def call(exe,*args,env_extra=None):
        r=subprocess.run([str(exe),*map(str,args)],capture_output=True,timeout=60,env={**env,**(env_extra or {})}); return r
    def record(name, fn):
        try: fn(); results.append({'case':name,'passed':True})
        except Exception as exc: results.append({'case':name,'passed':False,'error':repr(exc)})
    def success(r): assert r.returncode==0, (r.returncode,r.stdout.decode(errors='replace'),r.stderr.decode(errors='replace'))
    def rejected(r,code): assert r.returncode!=0 and code.encode() in r.stdout+r.stderr,(r.returncode,r.stdout,r.stderr)
    positives=['tests/e6_native_closure/iterator.idiom','tests/e6_native_closure/pure.idiom','tests/e6_native_closure/paths.idiom','tests/e6b_cells/direct_mutation.idiom','tests/e6b_cells/field_identity_shadow.idiom','tests/e6b_cells/conditional_move.idiom','tests/e6b_cells/control.idiom','tests/e6b_cells/parameter_move_bad.idiom','tests/e6b_cells/aggregates.idiom','tests/e6b_cells/loop.idiom']
    for i,name in enumerate(positives):
        def positive():
            src=ROOT/name; old=w/f'{i}-old.c'; new=w/f'{i}-new.c'; strict=w/f'{i}-strict.c'; report=w/f'{i}-report.json'
            success(call(parent,'emit',src,old)); success(call(compiler,'emit',src,new)); success(call(compiler,'emit','--ownership-required',src,strict)); assert old.read_bytes()==new.read_bytes()==strict.read_bytes(), 'C99 drift'
            success(call(compiler,'semantic','--ownership-required',src,report)); j=json.loads(report.read_text()); assert j['operation_cfg']['ordinary_gate'] is True
            replay=compare(j); assert replay['complete'] and replay['native_states_matched'] and not replay['violations'],replay
            if name.endswith('/paths.idiom'):
                bindings={b['id']:b for b in j['bindings'] if b['name']=='pair'}; assert len(bindings)==2
                fields=[x['ownership_path'] for x in j['expressions'] if x['kind']=='Field' and x['ownership_path'] and len(x['ownership_path']['fields'])==2]
                assert [(x['binding'],x['fields']) for x in fields]==[(min(bindings),['left','value']),(max(bindings),['left','value']),(max(bindings),['right','value']),(min(bindings),['right','value'])], fields
            for cc in ('gcc','clang'):
                exe=w/f'{i}-{cc}'; success(call(compiler,'build','--ownership-required',src,'-o',exe,env_extra={'IDIOM_CC':cc})); result=call(exe); success(result)
                if name.endswith('/paths.idiom'): assert result.stdout==b'1\n3\n5\n2\n',result
                if name.endswith('/pure.idiom'): assert result.stdout==b'7\n',result
        record('admitted:'+name,positive)
    for i,name in enumerate(['tests/e6b/branch_handles.idiom','tests/e6b_cells/multi_handler.idiom']):
        def negative():
            src=ROOT/name; success(call(parent,'check',src)); success(call(compiler,'check',src)); out=w/f'unsupported-{i}.c'; rejected(call(compiler,'emit','--ownership-required',src,out),'E6B-ADM001'); assert not out.exists(); r=w/f'unsupported-{i}.json'; rejected(call(compiler,'semantic','--ownership-required',src,r),'E6B-ADM001'); assert not r.exists(); rejected(call(compiler,'check','--ownership-required',src),'E6B-ADM001'); exe=w/f'unsupported-{i}'; rejected(call(compiler,'build','--ownership-required',src,'-o',exe),'E6B-ADM001'); assert not exe.exists(); rejected(call(compiler,'run','--ownership-required',src),'E6B-ADM001')
        record('unsupported:'+name,negative)
    def budget():
        src=w/'budget.idiom'; src.write_text('module Budget contains\n    routine main of type action implements\n'+''.join(f'        create v{i} of type integer set to {i}\n' for i in range(65))+'        show v64\n'); success(call(compiler,'check',src)); out=w/'budget.c'; rejected(call(compiler,'emit','--ownership-required',src,out),'E6B-ADM002'); assert not out.exists()
    record('binding budget fails closed',budget)
    def legacy_error():
        src=ROOT/'tests/e6b_cells/borrow_move_bad.idiom'; old=call(parent,'check',src); new=call(compiler,'check','--ownership-required',src); assert old.returncode!=0 and (old.returncode,old.stdout,old.stderr)==(new.returncode,new.stdout,new.stderr),(old,new)
    record('legacy diagnostic precedence',legacy_error)
summary={'cases':len(results),'passed':sum(x['passed'] for x in results),'rows':results}; a.output.write_text(json.dumps(summary,indent=2)+'\n'); print(json.dumps(summary,indent=2)); raise SystemExit(summary['passed']!=summary['cases'])
