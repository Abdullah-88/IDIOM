#!/usr/bin/env python3
import argparse, copy, importlib.util, json, os, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
replay=load('resource_effect_replay',ROOT/'tools/replay-resource-effects.py').replay
old=load('native_resource_fixture',ROOT/'tests/e6_native_resource/check.py')
flow=load('native_resource_flow',ROOT/'tests/e6_resource_flow/check.py')
a=argparse.ArgumentParser();a.add_argument('compiler',type=Path);a.add_argument('output',type=Path);a=a.parse_args();cc=a.compiler.resolve();out=a.output;out.mkdir(parents=True,exist_ok=True)
rows=[]
def check(name,fn):
    row={'case':name,'passed':False}
    try:row.update(fn() or {});row['passed']=True
    except Exception as e:row['error']=repr(e)
    rows.append(row);print(name,'PASS' if row['passed'] else row['error'],flush=True)

cases=[('transitive',HERE/'transitive.idiom','0\n14\n9\n'),('recursive',HERE/'recursive.idiom','7\n'),('file_return',ROOT/'tests/e6_native_resource/early_return.idiom','return cleanup passed\n'),('exception',ROOT/'tests/e6_resource_flow/branch_exception.idiom','branch exception passed\n'),('custom_promotion',ROOT/'tests/e6_native_promotion/managed.idiom','construct\nconstruct\n0\n41\n41\nparent done\ndispose\n41\n41\ndispose\n55\n55\ndone\n'),('mixed_family',ROOT/'tests/e6_buffer/mixed.idiom','0\n0\n-1\n0\nmixed resources passed\n')]
for name,src,expected in cases:
    def positive(name=name,src=src,expected=expected):
        c=out/(name+'.c'); plain=out/(name+'-ordinary.c');j=out/(name+'.json')
        old.ok(old.run([cc,'emit','--ownership-required',src,c]));old.ok(old.run([cc,'emit',src,plain]));assert c.read_bytes()==plain.read_bytes()
        old.ok(old.run([cc,'semantic','--ownership-required',src,j]));report=json.loads(j.read_text());result=replay(report)
        if name in ('transitive','recursive','file_return','exception'):
            _,states,cleanup=flow.replay(report,src) if name not in ('transitive',) else (0,0,0)
            result.update(resource_state_replays=states,cleanup_edges=cleanup)
        # The mixed-family fixture is lexical and the older runtime fixture returns EOF for empty buffer.
        for tool,flags in [('gcc',['-O2']),('clang',old.SAN)]:
            exe=out/(name+'-'+tool);old.ok(old.run([tool,*old.FLAGS,*flags,c,'-o',exe]));z=old.run([exe],limit=True);old.ok(z);assert z.stdout==expected.encode() and not z.stderr,(z.stdout,z.stderr,expected);exe.unlink()
        if name=='transitive':
            rids={r['name']:r['id'] for r in report['routines']};f=report['operation_cfg']['resource_effects'];assert not any(x['routine']==rids['unrelated'] for x in f);assert {x['nominal_type'] for x in f if x['routine']==rids['main']}=={'FileResource','BufferResource'}
        return result
    check(name,positive)
# Verify the independent checker rejects corrupted evidence, not just accepts compiler output.
if (out/'transitive.json').exists():
    report=json.loads((out/'transitive.json').read_text())
    for mutation in ('drop','duplicate','wrong_direct','wrong_type','wrong_policy','wrong_routine'):
        def negative(mutation=mutation):
            j=copy.deepcopy(report);f=j['operation_cfg']['resource_effects']
            if mutation=='drop':f.pop()
            elif mutation=='duplicate':f.append(copy.deepcopy(f[0]))
            elif mutation=='wrong_direct':f[0]['direct']=not f[0]['direct']
            elif mutation=='wrong_type':f[0]['nominal_type']='BogusResource'
            elif mutation=='wrong_policy':f[0]['cleanup_policy']='no-cleanup'
            else:f[0]['routine']=-9
            try:replay(j)
            except AssertionError:return {}
            raise AssertionError('mutated report accepted')
        check('replay_reject_'+mutation,negative)
for name in ('argument_escape','read_after_move','double_close','escape_handler'):
    def reject(name=name):
        dest=out/(name+'.c');dest.write_text('sentinel');src=ROOT/'tests/e6_native_resource'/(name+'.idiom');z=old.run([cc,'emit','--ownership-required',src,dest]);assert z.returncode!=0 and old.NEG[name].encode() in z.stdout+z.stderr and dest.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
    check('reject_'+name,reject)
summary={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows}
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'], '/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
