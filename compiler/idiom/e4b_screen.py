"""E4B issue/recovery engine: compile, execute and check fail-closed diagnostics.
Only known bundled fixture programs run. No user-supplied source is executed here.
"""
from pathlib import Path
import argparse,json,os,subprocess,tempfile,shutil
from .e4_storage_requalified import storage_requalification
from .__main__ import ROOT, BS, FLAGS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    base=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
    def run(args,w,timeout=30):
        q=subprocess.run(list(map(str,args)),cwd=w,env=base,capture_output=True,text=True,timeout=timeout);return [q.returncode,q.stdout,q.stderr]
    def check(name,observed,expected=True):
        ok=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    path=ROOT/'tests/e4b'
    positives={
        '../e1_e5_blockers/direct_issue.idiom':[0,'41\ndirect\ntrue\nnote\n',''],
        'basic.idiom':[0,'start\ncaught\nend\n',''],
        'normal.idiom':[0,'before\nafter\n',''],
        'nested.idiom':[0,'outer catches\nfirst\ndone\n',''],
        'calculation.idiom':[0,'zero\n19\n42\n',''],
        'always_raises.idiom':[0,'17\n',''],
        'borrow.idiom':[0,'safe\n2\n',''],
        'gc_pressure.idiom':[0,'kept\n300\n',''],
        'generic.idiom':[0,'42\n',''],
        'reraise.idiom':[0,'recovered: original\n',''],
        'modules/main.idiom':[0,'beta\nalpha\n',''],
        'unhandled.idiom':[70,'','IDIOM-UNHANDLED-ISSUE: Failure: unhandled payload\n'],
        'mismatch_unhandled.idiom':[70,'','IDIOM-UNHANDLED-ISSUE: TwoFault: not matched\n'],
        'popped_handler.idiom':[70,'normal\n','IDIOM-UNHANDLED-ISSUE: Failure: outside\n'],
        'fatal_assertion.idiom':[70,'','IDIOM-RUNTIME-ERROR: assertion failed\n'],
    }
    with tempfile.TemporaryDirectory(prefix='idiom-e4b-') as td:
        w=Path(td)
        for i,(name,expected) in enumerate(positives.items()):
            src=path/name;c=w/f'case{i}.c';q=run([exe,'emit',src,c],w);check(name+' emit',q,[0,'',''])
            if q[0]!=0:continue
            for cc,san in [('gcc',False),('clang',False),('clang',True)]:
                b=w/f'case{i}-{cc}-{san}';flags=[*FLAGS,'-O2' if not san else '-O1','-I',BS/'user_runtime']+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run([cc,*flags,c,'-o',b],w);check(name+f' {cc} sanitizer={san} build',q,[0,'',''])
                if q[0]==0:check(name+f' {cc} sanitizer={san} execute',run([b],w),expected)
        issue='    issue Failure carries\n        property message of type string\n'
        pre='module Rejected contains\n'+issue+'    routine main of type action implements\n'
        good_recover='        recover taking err of type Failure then\n            show message from err\n'
        negative={
            'undeclared-issue':(pre+'        raise Missing taking "x"\n','S0-P004'),
            'wrong-payload':(pre+'        raise Failure taking 7\n','S0-T004'),
            'wrong-payload-boolean':(pre+'        raise Failure taking true\n','S0-T004'),
            'wrong-payload-list':(pre+'        create x of type list of integer set to empty list of integer\n        raise Failure taking x\n','S0-T004'),
            'missing-recover':(pre+'        attempt\n            show "x"\n','E4B-P001'),
            'wrong-recover-type':(pre+'        attempt\n            raise Failure\n        recover taking err of type Missing then\n            show "x"\n','E4B-P001'),
            'issue-not-blueprint':('module Rejected contains\n    blueprint Failure defines\n        property message of type string\n    routine main of type action implements\n        raise Failure\n','S0-P004'),
            'duplicate-issue':('module Rejected contains\n'+issue+issue+'    routine main of type action implements\n        show "x"\n',None),
            'unsupported-issue-field':('module Rejected contains\n    issue Failure carries\n        property code of type integer\n    routine main of type action implements\n        show "x"\n',None),
            'unsupported-nested-field':('module Rejected contains\n'+issue+'        property code of type list of list of integer\n    routine main of type action implements\n        show "x"\n',None),
            'mutate-protected':(pre+'        create mutable x of type integer set to 0\n        attempt\n            set x to 1\n'+good_recover,'E4B-P002'),
            'append-protected':(pre+'        create mutable x of type list of integer set to empty list of integer\n        attempt\n            append 1 into x\n'+good_recover,'E4B-P002'),
            'move-protected':(pre+'        create mutable x of type string set to "x"\n        attempt\n            create y of type string set to move x\n'+good_recover,'E4B-P002'),
            'exclusive-protected':(pre+'        create mutable x of type integer set to 0\n        attempt\n            exclusive x guarding\n                show x\n'+good_recover,'E4B-P002'),
            'break-protected':(pre+'        while true loop\n            attempt\n                break\n            recover taking err of type Failure then\n                show message from err\n','E4B-P002'),
            'continue-protected':(pre+'        while true loop\n            attempt\n                continue\n            recover taking err of type Failure then\n                show message from err\n','E4B-P002'),
            'return-protected':('module Rejected contains\n'+issue+'    routine work of type calculation giving back integer implements\n        attempt\n            give back 1\n        recover taking err of type Failure then\n            give back 2\n    routine main of type action implements\n        show "x"\n','E4B-P002'),
            'recovery-binding-escapes':(pre+'        attempt\n            raise Failure\n'+good_recover+'        show message from err\n','S0-T003'),
            'unused-generic-wrong-payload':((path/'invalid_generic.idiom').read_text(),'S0-T004'),
        }
        for i,(name,(raw,code)) in enumerate(negative.items()):
            src=w/f'bad{i}.idiom';c=w/f'bad{i}.c';src.write_text(raw);c.write_bytes(b'KEEP\n');q=run([exe,'emit',src,c],w)
            # E4C explicitly extends these three formerly rejected normal control transfers.
            # The original source and former E4B diagnostic are retained above.
            if name in ('break-protected','continue-protected','return-protected'):
                check(name+' E4C reclassification: accepted',q==[0,'',''] and b'idiom_issue_restore(' in c.read_bytes())
            elif name in ('mutate-protected','append-protected','move-protected'):
                check(name+' stable-storage requalification',storage_requalification(run,q,c,w,BS,FLAGS))
            else:check(name+' rejected with output preserved',q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and (code is None or q[2].split('|')[1]==code) and c.read_bytes()==b'KEEP\n')
        q=run([exe,'typed-interfaces',path/'modules/main.idiom'],w)
        if q[0]==0:
            d=json.loads(q[1]);issues=[e for m in d['modules'] for e in m['exports'] if e['category']=='issue'];check('distinct exported issue type identities',len(issues)==2 and len({e['identity'] for e in issues})==2 and all(e['signature']['properties']==[{'name':'message','type':{'name':'string','element':None}}] for e in issues))
        else:check('typed issue interfaces',q,[0,'',''])
        q=run([exe,'test',path/'basic.idiom',path/'nested.idiom'],w);check('native test runner accepts recovered programs',q[0]==0 and '2/2 passed' in q[2])
        q=run([exe,'test',path/'unhandled.idiom',path/'basic.idiom'],w);check('native runner detects unhandled issue and continues',q[0]==1 and '1/2 passed' in q[2] and 'start\ncaught\nend\n' in q[1])
        q=run([exe,'run',path/'modules/main.idiom'],w);check('native CLI module exception execution',q,[0,'beta\nalpha\n',''])
        c=w/'ordinary.c';q=run([exe,'emit',ROOT/'examples/positive/01_hello.idiom',c],w);check('ordinary programs do not emit exception-specific GCC pragma',q[0]==0 and b'Wclobbered' not in c.read_bytes() and b'idiom_issue_push' not in c.read_bytes())
    a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print('checks',sum(x['passed'] for x in rows),'/',len(rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
