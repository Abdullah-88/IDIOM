"""E5E bounded checked-handle and record-issue regression (native compiler)."""
from pathlib import Path
import argparse,json,os,subprocess,tempfile
from .__main__ import ROOT,BS,FLAGS
from .e3d_separate import build

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def run(cmd,w):
        try:
            q=subprocess.run(list(map(str,cmd)),cwd=w,env=env,capture_output=True,text=True,timeout=30);return [q.returncode,q.stdout,q.stderr]
        except subprocess.TimeoutExpired:return [124,'','timeout']
    def ck(name,observed,expected=True):
        passed=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=passed));print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    fixture=ROOT/'tests/e5e'
    pre='module HandleChecks contains\n    routine worker of type calculation taking n of type integer giving back integer implements\n        give back n\n    routine main of type action implements\n'
    head='        attempt\n';recover='        recover taking err of type TaskFailure then\n            show message from err\n';create='            create ticket of type task handle set to start task worker taking 7\n';join='            join task ticket\n'
    def body(s):return pre+head+s+recover
    positives={'handles':((fixture/'handles.idiom').read_text(),'49\n81\ntask cancelled\n'), 'record_issue':((fixture/'record_issue.idiom').read_text(),'42\ntrue\nsecond\n3\n2\n'), 'record_stress':((fixture/'record_stress.idiom').read_text(),'300\n'), 'record_generic':((fixture/'record_generic.idiom').read_text(),'42\ntrue\nsecond\n3\n2\n'), 'loop_handle':((fixture/'loop_handle.idiom').read_text(),'5\n'), 'legacy':(body(create.replace('task handle','integer')+join),'7\n'), 'literal_name':(body(create+'            show "ticket"\n'+join),'ticket\n7\n'), 'unwind':(body(create+'            raise TaskFailure taking "unwind"\n'+join),'unwind\n'), 'unwind_active':(body(create+'            raise TaskFailure taking "active unwind"\n'+join).replace('        give back n\n','        while not task cancellation requested loop\n            verify true\n        give back n\n'),'active unwind\n')}
    # E6B intentionally permits live handles across ordinary branches and loops
    # where the CFG proves a single normal-path join. Retain both cases.
    positives['branch_live']=(body(create+'            if true then\n                show 1\n'+join),'1\n7\n')
    positives['loop_live']=(body(create+'            while false loop\n                show 1\n'+join),'7\n')
    bad={
        'copy':body(create+'            create copy of type integer set to ticket\n'+join),
        'show':body(create+'            show ticket\n'+join),
        'arithmetic':body(create+'            show ticket plus 1\n'+join),
        'double_join':body(create+join+join),
        'cancel_after_join':body(create+join+'            cancel task ticket\n'),
        'no_join':body(create+'            show 1\n'),
        'conditional_join':body(create+'            if true then\n    '+join),
        'early_return':body(create+'            give back 1\n'+join),
        'outside':pre+create[4:]+join[4:],
        'mutable':body(create.replace('create ticket','create mutable ticket')+join),
        'nonspawn':body(create.replace('start task worker taking 7','7')+join),
        'legacy_mix':body(create+'            create other of type integer set to start task worker taking 8\n'+join),
        'forged_join':body(create+'            join task 42\n'+join),
        'forged_cancel':body(create+'            cancel task 42\n'+join),
        'escape_to_call':body(create+'            show worker taking ticket\n'+join),
        'escape_in_list':body(create+'            create vals of type list of integer set to list of integer containing ticket\n'+join),
        'move':body(create+'            create copy of type integer set to move ticket\n'+join),
        'shadow':body(create+'            create ticket of type integer set to 1\n'+join),
        'after_scope':body(create+join)+'        show ticket\n',
        'quoted_type':body(create.replace('task handle','"task" "handle"')+join),
        'use_before_start':body(join+create+join),
        'recover_join':pre+head+create+'        recover taking err of type TaskFailure then\n'+join,
        'join_nested_expression':body(create+'            show (join task ticket) plus 1\n'),
        'record_wrong_payload':(fixture/'record_issue.idiom').read_text().replace('raise Failure taking info','raise Failure taking 1'),
        'record_missing_payload':(fixture/'record_issue.idiom').read_text().replace('raise Failure taking info','raise Failure'),
        'record_unknown_type':(fixture/'record_issue.idiom').read_text().replace('property message of type Detail','property message of type Missing'),
        'record_nominal_mismatch':(fixture/'record_issue.idiom').read_text().replace('    issue Failure carries','    blueprint OtherDetail defines\n        property code of type integer\n        property words of type list of string\n        property retry of type boolean\n    issue Failure carries').replace('property message of type Detail','property message of type OtherDetail'),
        'generic_checked_handle':body(create+join).replace('routine main of type action implements','routine helper of type action generic over T taking unused of type T implements')+'    routine main of type action implements\n        show 1\n',
    }
    with tempfile.TemporaryDirectory(prefix='idiom-e5e-') as td:
        w=Path(td)
        for i,(name,(source,out)) in enumerate(positives.items()):
            src=w/f'{name}.idiom';src.write_text(source);c=w/f'{name}.c';q=run([exe,'emit',src,c],w);ck(name+' emit',q,[0,'',''])
            if q[0]:continue
            for cc,san in [('gcc',False),('clang',False),('clang',True)]:
                binary=w/f'{i}-{cc}-{san}';flags=[*FLAGS,'-O1' if san else '-O2','-I',BS/'user_runtime']+(['-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run([cc,*flags,c,'-o',binary],w);ck(name+f' {cc} sanitizer={san} build',q,[0,'',''])
                if q[0]==0:ck(name+f' {cc} sanitizer={san} execute',run([binary],w),[0,out,''])
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/f'separate-{cc}-{san}'
            try:
                build(exe,fixture/'separate/main.idiom',dest,None,cc,san)
                ck(f'independent record issue {cc} sanitizer={san}',run([dest/'program'],w),[0,'42\nalpha\n42\ntrue\n7\n',''])
                q=run(['nm','-u',dest/'leaf-Alpha/module.o'],w)
                ck(f'independent record transport {cc} sanitizer={san}','idiom_issue_raise_box' in q[1])
            except Exception as e:ck('independent record issue '+cc+str(san),repr(e),'build success')
        ck('qualified whole-program record issues',run([exe,'run',fixture/'separate/main.idiom'],w),[0,'42\nalpha\n42\ntrue\n7\n',''])
        ck('qualified checked task',run([exe,'run',fixture/'task_modules/main.idiom'],w),[0,'42\n',''])
        for name,source in bad.items():
            src=w/f'{name}.idiom';src.write_text(source);c=w/f'{name}.c';c.write_text('KEEP\n');q=run([exe,'emit',src,c],w);ck(name+' rejected without clobber',q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and c.read_text()=='KEEP\n')
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print('checks',sum(r['passed'] for r in rows),'/',len(rows));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
