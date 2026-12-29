"""E4D system, exception payload, isolated test, and independent object controls."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from .e4_storage_requalified import storage_requalification
from .__main__ import ROOT,BS,FLAGS
from .e3d_separate import build

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),IDIOM_E4D_TEST='hello',ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1');env.pop('IDIOM_E4D_NONEXISTENT',None)
    def run(args,w,timeout=40):
        q=subprocess.run(list(map(str,args)),cwd=w,env=env,capture_output=True,text=True,timeout=timeout);return [q.returncode,q.stdout,q.stderr]
    def check(name,observed,expected=True):
        passed=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=passed));print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    path=ROOT/'tests/e4d'
    positives={'list_payload.idiom':[0,'heap\nsecond\n42\ntrue\n',''],'system.idiom':[0,'literal; argument\n0\nhello\nclock ok\ncannot start process\nenvironment variable unavailable\nunsupported clock selector\n',''],'aggregate_pressure.idiom':[0,'changed\nkept\n300\n',''],'process_status.idiom':[0,'1\n127\n143\ninvalid process argument list\ninvalid process argument list\n',''],'stdlib/main.idiom':[0,'0\nhello\nclock ok\ncannot start process\n',''],'separate/main.idiom':[0,'alpha\n7\n','']}
    positives['../e1_e5_blockers/direct_issue.idiom']=[0,'41\ndirect\ntrue\nnote\n','']
    with tempfile.TemporaryDirectory(prefix='idiom-e4d-') as td:
        w=Path(td)
        for i,(name,expected) in enumerate(positives.items()):
            c=w/f'case{i}.c';q=run([exe,'emit',path/name,c],w);check(name+' emit',q,[0,'',''])
            if q[0]:continue
            for cc,san in [('gcc',False),('clang',False),('clang',True)]:
                b=w/f'case{i}-{cc}-{san}';flags=[*FLAGS,'-O1' if san else '-O2','-I',BS/'user_runtime']+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run([cc,*flags,c,'-o',b],w);check(name+f' {cc} sanitizer={san} build',q,[0,'',''])
                if not q[0]:check(name+f' {cc} sanitizer={san} execute',run([b],w),expected)
        pre='module Bad contains\n    issue Fault carries\n        property message of type list of integer\n    routine main of type action implements\n'
        negative={'wrong-list-leaf':pre+'        raise Fault taking list of boolean containing true\n','wrong-scalar':pre+'        raise Fault taking 7\n','missing-payload':pre+'        raise Fault\n','nested-list':pre.replace('list of integer','list of list of integer')+'        show 1\n','duplicate-fields':pre.replace('    routine main','        property message of type integer\n    routine main')+'        show 1\n','unsupported-multiple-fields':pre.replace('    routine main','        property other of type list of list of integer\n    routine main')+'        show 1\n','wrong-process-arg':pre+'        show execute checked process taking 7\n','wrong-process-list':pre+'        show execute checked process taking list of integer containing 7\n','wrong-environment-arg':pre+'        show read checked environment at 7\n','wrong-clock-arg':pre+'        show read checked clock at true\n','builtin-shadow':pre.replace('issue Fault','issue ProcessFailure')+'        show 1\n','outer-mutation':pre+'        create mutable x of type integer set to 1\n        attempt\n            set x to 2\n        recover taking err of type Fault then\n            show 1\n'}
        for i,(name,raw) in enumerate(negative.items()):
            src=w/f'bad{i}.idiom';c=w/f'bad{i}.c';src.write_text(raw);c.write_bytes(b'KEEP\n');q=run([exe,'emit',src,c],w)
            if name == 'outer-mutation':
                check(name+' stable-storage requalification',storage_requalification(run,q,c,w,BS,FLAGS))
            else:check(name+' rejected',q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and c.read_bytes()==b'KEEP\n')
        src=w/'unhandled.idiom';src.write_text(pre+'        raise Fault taking list of integer containing 7\n');check('unhandled aggregate issue',run([exe,'run',src],w),[70,'','IDIOM-UNHANDLED-ISSUE: Fault: <aggregate payload>\n'])
        q=run([exe,'test','--individual',path/'isolated.test.idiom'],w);check('individual tests continue after failure',q[0]==1 and q[1]=='first\nthird\nbeta\n' and all(x in q[2] for x in ['Alpha.First','Alpha.Failure','Alpha.Third','Beta.Third','3/4 passed']))
        q=run([exe,'test','--individual','--timeout','3',path/'timeout.test.idiom'],w);check('individual deadline and later test',q[0]==1 and q[1]=='after timeout\n' and all(x in q[2] for x in ['Timing.Slow','124','Timing.After','1/2 passed']))
        q=run([exe,'test','--individual',path/'list_payload.idiom'],w);check('ordinary file fallback',q[0]==0 and q[1]==positives['list_payload.idiom'][1] and '1/1 passed' in q[2])
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/f'obj-{cc}-{san}'
            try:
                build(exe,path/'separate/main.idiom',dest,None,cc,san);check('independent qualified issue ABI '+cc+str(san),run([dest/'program'],w),positives['separate/main.idiom']);q=run(['nm','-u',dest/'leaf-Alpha/module.o'],w);check('external aggregate transport '+cc+str(san),'U idiom_issue_raise_box' in q[1]);q=run(['nm','-g','--defined-only',dest/'runtime/module.o'],w);check('shared aggregate runtime '+cc+str(san),'T idiom_issue_raise_box' in q[1] and 'T idiom_issue_take_box' in q[1])
            except Exception as e:check('independent qualified issue ABI '+cc+str(san),repr(e),'build success')
    a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print('checks',sum(x['passed'] for x in rows),'/',len(rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
