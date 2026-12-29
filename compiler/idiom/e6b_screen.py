"""E6B native semantic integration, typed expressions, lexical ownership and CFG handle gates."""
from __future__ import annotations
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args(); exe=a.compiler.resolve(); rows=[]
    env=dict(os.environ, IDIOM_RUNTIME_DIR=str(BS/'user_runtime'), ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
    def ck(name,got,expected=True):
        ok=got==expected; rows.append(dict(case=name,observed=got,expected=expected,passed=ok)); print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    with tempfile.TemporaryDirectory(prefix='idiom-e6b-') as td:
        w=Path(td)
        def run(*cmd):
            try:
                q=subprocess.run(list(map(str,cmd)),cwd=w,env=env,capture_output=True,text=True,timeout=60)
                return [q.returncode,q.stdout,q.stderr]
            except subprocess.TimeoutExpired:return [124,'','timeout']
        fixtures={
            'branch_handles':'tests/e6b/branch_handles.idiom',
            'loop_live':'tests/e6b/loop_live.idiom',
            'throw_branch':'tests/e6b/throw_branch.idiom',
            'lexical':'tests/e6b/lexical.idiom',
            'merge_move':'tests/e6b/merge_move.idiom',
            'conditional_move':'tests/e6b/conditional_move.idiom',
            'evaluation_order':'tests/e6b/evaluation_order.idiom',
            'borrow_exception':'tests/e4b/borrow.idiom',
            'borrow_normal':'tests/e1/boolean_loop_borrow.idiom',
            'branch_move':'tests/cases/scoped/branch_move.idiom',
            'record_move':'tests/cases/attachments/move_build_field.idiom',
            'generic':'tests/e5e/record_generic.idiom',
            'modules':'tests/e5e/separate/main.idiom',
            'qualified_tasks':'tests/e5e/task_modules/main.idiom',
            'recursive':'tests/e6a/recursive.idiom',
            'escaping':'tests/e6a/escaping.idiom',
            'system':'tests/e6a/system_effects.idiom',
            'legacy_tasks':'tests/e5d/tasks.idiom',
            'nested':'tests/e6a/nested.idiom',
        }
        reports={}
        for name,rel in fixtures.items():
            src=ROOT/rel; dst=w/(name+'.json'); out=w/(name+'.c'); gated=w/(name+'-gated.c')
            q=run(exe,'semantic','--expressions',src,dst); ck(name+' extended report',q,[0,'',''])
            if q[0]!=0:continue
            x=json.loads(dst.read_bytes()); reports[name]=x; ck(name+' extension version',x['expression_ir_version'],1)
            es={e['id']:e for e in x['expressions']}; bs={b['id']:b for b in x['bindings']}; blocks={b['id']:b for b in x['blocks']}
            ck(name+' unique expression and binding identities',len(es)==len(x['expressions']) and len(bs)==len(x['bindings']))
            ck(name+' typed expression and operand closure',all(e['type'] and e['lowered_type'] and e['block'] in blocks and blocks[e['block']]['routine']==e['routine'] and all(c in es and es[c]['routine']==e['routine'] and es[c]['block']==e['block'] for c in e['children']) for e in es.values()))
            ck(name+' resolved Name/Move bindings',all(e['binding'] in bs and bs[e['binding']]['routine']==e['routine'] and bs[e['binding']]['type']==e['type'] for e in es.values() if e['kind'] in ('Name','Move')))
            ck(name+' ownership event and flow closure',all(e['binding'] in bs and e['block'] in blocks for e in x['ownership_events']) and all(f['binding'] in bs and all(s['block'] in blocks and 0<=s['before_mask']<=7 for s in f['states']) for f in x['value_flows']))
            ck(name+' ordinary ownership excludes handle types',all(bs[f['binding']]['type']!='task handle' for f in x['value_flows']))
            ck(name+' lexical loan edge closure',all(l['binding'] in bs and all(b in blocks for b in l['active_blocks']) and all(0<=i<len(x['edges']) for i in l['exit_edges']) for l in x['lexical_loans']))
            repeat=w/(name+'-again.json'); q=run(exe,'semantic','--expressions',src,repeat); ck(name+' deterministic report',q==[0,'',''] and repeat.read_bytes()==dst.read_bytes())
            q=run(exe,'emit',src,out); r=run(exe,'emit','--semantic-check',src,gated)
            ck(name+' ordinary and checked emission',q==r==[0,'',''] and out.read_bytes()==gated.read_bytes())
        if 'lexical' in reports:
            x=reports['lexical']; n=[b for b in x['bindings'] if b['name']=='n']; ck('three shadowed declarations have distinct ids',len(n)==3 and len({b['id'] for b in n})==3)
            ck('lexical name references have correct shadowed types',{(b['role'],b['type']) for b in n}=={('local','integer'),('local','string'),('iterator','integer')})
            ck('each shadowed declaration is used',all(any(e['binding']==b['id'] and e['kind']=='Name' for e in x['expressions']) for b in n))
            es={e['id']:e for e in x['expressions']}; slices=[e for e in es.values() if e['kind']=='Slice']; ck('slice ordered value/start/count types',[[es[c]['type'] for c in e['children']] for e in slices],[['string','integer','integer']])
            ck('short-circuit RHS marked',any(e['operator']=='and' and e['conditional_rhs'] for e in es.values()))
        if 'evaluation_order' in reports:
            x=reports['evaluation_order']; es={e['id']:e for e in x['expressions']}; builds=[e for e in es.values() if e['kind']=='Build']; ck('record initializer order represented as two calls',len(builds)==1 and [es[c]['kind'] for c in builds[0]['children']]==['Call','Call'])
        for name,kind in [('merge_move','move'),('conditional_move','conditional-move')]:
            if name not in reports:continue
            x=reports[name]; b=next(v for v in x['bindings'] if v['name']=='source'); events=[e for e in x['ownership_events'] if e['binding']==b['id']]; flow=next(f for f in x['value_flows'] if f['binding']==b['id']); states={s['block']:s['before_mask'] for s in flow['states']}; reset=next(e['block'] for e in events if e['kind']=='reset')
            ck(name+' move event classified',kind in {e['kind'] for e in events}); ck(name+' live-or-moved merge before reset',states[reset],6)
            after=next(e['to'] for e in x['edges'] if e['from']==reset and not e['issue']); ck(name+' reset restores live state',states[after],2)
        for name,exclusive in [('borrow_exception',False),('borrow_normal',True)]:
            if name not in reports:continue
            x=reports[name]; loans=x['lexical_loans']; ck(name+' loan type and active scope',len(loans)==1 and loans[0]['exclusive']==exclusive and bool(loans[0]['active_blocks']))
            if loans:
                l=loans[0]; edges=[x['edges'][i] for i in l['exit_edges']]; ck(name+' loan exits leave lexical scope',bool(edges) and all(e['from'] in l['active_blocks'] and e['to'] not in l['active_blocks'] for e in edges)); ck(name+' exceptional loan exit' if not exclusive else name+' normal loan exit',any(bool(e['issue']) != exclusive for e in edges))
        if 'branch_handles' in reports:
            x=reports['branch_handles']; h=x['handle_flows'][0]; states={s['block']:s['before_mask'] for s in h['states']}
            ck('two alternative join sites',len(h['joins']),2); ck('all joins reached live',all(states[j]==2 for j in h['joins'])); ck('both branch paths merge consumed',any(s==4 for s in states.values())); ck('checked handle source type remains nominal in IR',any(e['kind']=='Name' and e['type']=='task handle' and e['lowered_type']=='integer' for e in x['expressions'])); ck('spawn source type is checked handle',any(e['kind']=='Call' and e['type']=='task handle' and e['lowered_type']=='integer' for e in x['expressions']))
        if 'loop_live' in reports:
            x=reports['loop_live']; h=x['handle_flows'][0]; states={s['block']:s['before_mask'] for s in h['states']}; b=next(b for b in x['blocks'] if b['kind']=='While'); ck('handle live through loop fixed point',states[b['id']],2)
        # Actual independent native execution for both branch paths and aggregate ownership fixtures.
        programs={
            'branch_handles':[((), '49\ndone\n'),(('arg',),'50\ndone\n')],
            'loop_live':[((), '3\n7\n')],
            'throw_branch':[((), 'parent raised\n')],
            'lexical':[((), 'inner\n7\n73\n7\nbc\nfalse\n-9223372036854775808\n')],
            'merge_move':[((), 'original\nrestored\n'),(('arg',),'skipped\nrestored\n')],
            'conditional_move':[((), 'false\nrestored\n')],
            'evaluation_order':[((), '2\n1\n3\n')],
        }
        for name,variants in programs.items():
            if name not in reports:continue
            for cc,san in [('gcc',False),('clang',True)]:
                binary=w/(name+'-'+cc); flags=[*FLAGS,'-O1' if san else '-O2','-I',BS/'user_runtime']+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run(cc,*flags,w/(name+'-gated.c'),'-o',binary); ck(name+' '+cc+' native build',q,[0,'',''])
                if q[0]==0:
                    for args,expected in variants:ck(name+' '+cc+' execute '+str(args),run(binary,*args),[0,expected,''])
        branch=(ROOT/fixtures['branch_handles']).read_text(); inner='if number of arguments is 0 then\n                join task ticket\n            otherwise\n                create answer of type integer set to join task ticket\n                show answer plus 1'
        invalid={
            'missing_branch':branch.replace('create answer of type integer set to join task ticket\n                show answer plus 1','show 1'),
            'double_branch':branch.replace('show "done"','join task ticket'),
            'cancel_after_branch':branch.replace('show "done"','cancel task ticket'),
            'cancel_only_branch':branch.replace('join task ticket\n            otherwise','cancel task ticket\n            otherwise'),
            'join_in_loop':branch.replace(inner,'while true loop\n                join task ticket'),
            'join_in_inner_attempt':branch.replace(inner,'attempt\n                join task ticket\n            recover taking other of type TaskFailure then\n                show message from other'),
            'normal_escape_break':'''module EarlyExit contains
    routine worker of type calculation taking n of type integer giving back integer implements
        give back n
    routine main of type action implements
        while true loop
            attempt
                create ticket of type task handle set to start task worker taking 7
                break
                join task ticket
            recover taking err of type TaskFailure then
                show message from err
''',
            'normal_escape_return':'''module EarlyReturn contains
    routine worker of type calculation taking n of type integer giving back integer implements
        give back n
    routine helper of type calculation taking n of type integer giving back integer implements
        attempt
            create ticket of type task handle set to start task worker taking n
            give back 0
            join task ticket
        recover taking err of type TaskFailure then
            show message from err
        give back 1
    routine main of type action implements
        show helper taking 7
''',
        }
        for name,src_text in invalid.items():
            src=w/(name+'.idiom'); src.write_text(src_text); dest=w/(name+'.c'); dest.write_text('KEEP\n'); q=run(exe,'emit',src,dest)
            ck(name+' mandatory CFG/source gate',q[0]==2 and q[1]=='' and ('E6A-OWN' in q[2] or 'E5E-' in q[2]) and dest.read_text()=='KEEP\n')
            r=run(exe,'semantic','--expressions',src,w/'invalid.json');ck(name+' report rejects same diagnostic',r==q and not (w/'invalid.json').exists())
        # Ordinary command gates must not publish outputs or execute after policy failure.
        escaping=ROOT/fixtures['escaping']; safe=ROOT/fixtures['branch_handles']; dest=w/'policy.c';dest.write_text('KEEP\n');q=run(exe,'emit','--no-escaping',escaping,dest)
        ck('emit policy rejects without replacing output',q==[2,'','IDIOM-S1|E6A-EFFECT001|0|0\n'] and dest.read_text()=='KEEP\n')
        ck('check policy rejects escaping effect',run(exe,'check','--no-escaping',escaping),q)
        ck('build policy rejects and publishes no executable',run(exe,'build','--no-escaping',escaping,'-o',w/'blocked')==q and not (w/'blocked').exists())
        ck('run policy rejects before execution',run(exe,'run','--no-escaping',escaping),q)
        ck('safe check with effect policy',run(exe,'check','--no-escaping',safe),[0,'',''])
        ck('safe run with effect policy and argument',run(exe,'run','--no-escaping',safe,'--','arg'),[0,'50\ndone\n',''])
        ck('safe build with effect policy',run(exe,'build','--no-escaping',safe,'-o',w/'safe'),[0,'',''])
        ck('safe executable output',run(w/'safe'),[0,'49\ndone\n',''])
        ck('semantic checking does not execute application',run(exe,'check','--semantic-check',ROOT/fixtures['lexical']),[0,'',''])
        bad=w/'bad.idiom';bad.write_text('module Invalid contains\n    routine main of type action implements\n        show missing\n')
        q=run(exe,'emit',bad,w/'bad.c');r=run(exe,'emit','--semantic-check',bad,w/'bad.c');ck('original diagnostic precedence unchanged',q==r and q[0]==2 and not (w/'bad.c').exists())
        big=w/'big.idiom';dest=w/'bounded.json'
        for count in (129,256,257):
            big.write_text('module ManyBindings contains\n    routine main of type action implements\n'+''.join('        create n'+str(i)+' of type integer set to 1\n' for i in range(count))+'        show 1\n')
            dest.write_text('KEEP\n');q=run(exe,'semantic','--expressions',big,dest)
            if count<=256:ck(f'extended binding count {count} accepted',q[0]==0 and dest.read_text()!='KEEP\n')
            else:ck('extended binding resource limit preserves output',q[0]==2 and 'E6B-LIM001' in q[2] and dest.read_text()=='KEEP\n')
        ck('ordinary compiler does not impose extended report bound',run(exe,'check',big),[0,'',''])
    a.output.write_text(json.dumps(rows,indent=2)+'\n'); print('checks',sum(r['passed'] for r in rows),'/',len(rows),flush=True)
    return int(not all(r['passed'] for r in rows))

if __name__=='__main__':raise SystemExit(main())
