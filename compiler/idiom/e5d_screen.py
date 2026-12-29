"""E5D native language task regression. Only repository-owned/generated fixtures run."""
from pathlib import Path
import argparse, json, os, subprocess, tempfile
from .__main__ import ROOT, BS, FLAGS
from .e3d_separate import build
from .effect_inventory import inventory

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    def run(cmd,w,timeout=30):
        try:
            q=subprocess.run(list(map(str,cmd)),cwd=w,env=env,capture_output=True,text=True,timeout=timeout);return [q.returncode,q.stdout,q.stderr]
        except subprocess.TimeoutExpired:return [124,'','timeout']
    def ck(name,observed,expected=True):
        passed=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=passed));print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    path=ROOT/'tests/e5d'
    positives={'tasks.idiom':'49\n81\nBadWorker: worker failed\ntask cancelled\nunwind\n9\ninvalid, foreign or joined task ticket\ndone\n','rendezvous.idiom':'1\n2\n','cleanup.idiom':'17\n3\n','foreign.idiom':'TaskFailure: invalid, foreign or joined task ticket\nparent survived\n','stress.idiom':'100\n','aggregate_failure.idiom':'WorkerError: <aggregate payload>\n','modules/main.idiom':'42\n'}
    with tempfile.TemporaryDirectory(prefix='idiom-e5d-') as td:
        w=Path(td)
        for i,(name,out) in enumerate(positives.items()):
            c=w/f'case{i}.c';q=run([exe,'emit',path/name,c],w);ck(name+' emit',q,[0,'',''])
            if q[0]:continue
            for cc,san in [('gcc',False),('clang',False),('clang',True)]:
                b=w/f'case{i}-{cc}-{san}';flags=[*FLAGS,'-O1' if san else '-O2','-I',BS/'user_runtime']+(['-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run([cc,*flags,c,'-o',b],w);ck(name+f' {cc} sanitizer={san} build',q,[0,'',''])
                if not q[0]:
                    r=w/f'run{i}-{cc}-{san}';r.mkdir();ck(name+f' {cc} sanitizer={san} execution',run([b],r),[0,out,''])
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            b=w/f'native-{cc}-{san}';flags=[*FLAGS,'-O1' if san else '-O2','-I',BS/'user_runtime']+(['-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
            q=run([cc,*flags,path/'native_tasks.c','-o',b],w);ck(f'native task harness {cc} sanitizer={san} build',q,[0,'',''])
            if not q[0]:ck(f'native task harness {cc} sanitizer={san} execution',run([b],w),[0,'PASS: results, worker failure, cancellation, unwind and cleanup\n',''])
        pre='module Bad contains\n    routine main of type action implements\n'
        worker='    routine worker of type calculation taking n of type integer giving back integer implements\n        give back n\n'
        bad={'string-target':(path/'bad_target.idiom').read_text(),'string-join':(path/'bad_join.idiom').read_text(),
             'boolean-cancel':pre+'        cancel task true\n',
             'wrong-worker-arg':pre.replace('    routine main',worker+'    routine main')+'        show start task worker taking "bad"\n',
             'wrong-worker-result':pre.replace('    routine main',worker.replace('back integer','back boolean').replace('back n','back true')+'    routine main')+'        show start task worker taking 1\n',
             'wrong-worker-arity':pre.replace('    routine main',worker.replace('giving back','and m of type integer giving back')+'    routine main')+'        show start task worker taking 1\n',
             'action-target':pre.replace('    routine main','    routine worker of type action taking n of type integer implements\n        show n\n    routine main')+'        show start task worker taking 1\n',
             'unknown-worker':pre+'        show start task missing taking 1\n'}
        for i,(name,raw) in enumerate(bad.items()):
            src=w/f'bad{i}.idiom';c=w/f'bad{i}.c';src.write_text(raw);c.write_bytes(b'KEEP\n');q=run([exe,'emit',src,c],w);ck(name+' rejected without clobber',q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and c.read_bytes()==b'KEEP\n')
        src=w/'outside.idiom';src.write_text(pre.replace('    routine main',worker+'    routine main')+'        show start task worker taking 1\n');ck('task start without dynamic scope',run([exe,'run',src],w),[70,'','IDIOM-UNHANDLED-ISSUE: TaskFailure: task start requires an active attempt scope\n'])
        src=w/'invalid.idiom';src.write_text(pre+'        attempt\n            join task 0\n        recover taking err of type TaskFailure then\n            show message from err\n');ck('invalid ticket recoverable',run([exe,'run',src],w),[0,'invalid, foreign or joined task ticket\n',''])
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/f'separate-{cc}-{san}'
            try:
                build(exe,path/'modules/main.idiom',dest,None,cc,san);ck(f'independent module task {cc} sanitizer={san}',run([dest/'program'],w),[0,'42\n','']);q=run(['nm','-u',dest/'application/module.o'],w);ck(f'independent native callback and shared task runtime {cc} sanitizer={san}','idiom_e3d_export_6_Worker_compute' in q[1] and 'idiom_lang_task_start' in q[1])
            except Exception as e:ck('separate build '+cc+str(san),repr(e),'build success')
        try:
            r={x['native_identity']:x for x in inventory(exe,path/'tasks.idiom')['routines']};ck('task callback effect inventory',r['idiom_r_main']['worker_reachable_raises_including_caught'],{'idiom_r_square':[],'idiom_r_spinning':[],'idiom_r_worker':['BadWorker']});ck('TaskFailure is a direct parent effect','TaskFailure' in r['idiom_r_main']['direct_raises'])
        except Exception as e:ck('task effect inventory',repr(e),'success')
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print('checks',sum(x['passed'] for x in rows),'/',len(rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
