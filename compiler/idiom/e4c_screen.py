"""E4C focused controls; execute only the bundled and generated test fixtures."""
from pathlib import Path
import argparse, json, os, shutil, subprocess, tempfile
from .e4_storage_requalified import storage_requalification
from .__main__ import ROOT, BS, FLAGS
from .e3d_separate import build


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    env=dict(os.environ, IDIOM_RUNTIME_DIR=str(BS/'user_runtime'), IDIOM_STDLIB_DIR=str(ROOT/'stdlib'), ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
    def run(args,w,timeout=40):
        q=subprocess.run(list(map(str,args)),cwd=w,env=env,capture_output=True,text=True,timeout=timeout);return [q.returncode,q.stdout,q.stderr]
    def check(name,observed,expected=True):
        passed=observed==expected;rows.append(dict(case=name,observed=observed,expected=expected,passed=passed));print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    path=ROOT/'tests/e4c'
    positives={
        'multiple.idiom':[0,'-9223372036854775808\nfalse\nhello\ndone\n',''],
        'scalars.idiom':[0,'9223372036854775807\ntrue\n',''],
        'propagate.idiom':[0,'42\ndone\n',''],
        'unmatched.idiom':[0,'7\ndone\n',''],
        'normal.idiom':[70,'normal\n','IDIOM-UNHANDLED-ISSUE: Fault: 7\n'],
        'control.idiom':[0,'19\n23\n1\n3\n77\n',''],
        'handler_marks.idiom':[0,'17\n19\n23\n80\n31\n',''],
        'locals.idiom':[0,'2\n7\nmessage\nkept\n',''],
        'generic.idiom':[0,'7\nok\n9\n',''],
        'suite.test.idiom':[0,'addition\nsubtraction\nother\n',''],
        'checked_io.idiom':[0,'hello\ncannot read file\ncannot write file\ninvalid UTF-8 or NUL in file\ndone\n',''],
        'stdlib/main.idiom':[0,'library\ncannot read file\n',''],
        'separate/main.idiom':[0,'123\npayload: heap\ntrue\ndone\n',''],
    }
    with tempfile.TemporaryDirectory(prefix='idiom-e4c-') as td:
        w=Path(td);(w/'e4c-bad-utf8.txt').write_bytes(b'\xff')
        for i,(name,expected) in enumerate(positives.items()):
            src=path/name;c=w/f'case{i}.c';q=run([exe,'emit',src,c],w);check(name+' emit',q,[0,'',''])
            if q[0]!=0:continue
            for cc,san in [('gcc',False),('clang',False),('clang',True)]:
                b=w/f'case{i}-{cc}-{san}';flags=[*FLAGS,'-O2' if not san else '-O1','-I',BS/'user_runtime']+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                q=run([cc,*flags,c,'-o',b],w);check(name+f' {cc} sanitizer={san} build',q,[0,'',''])
                if q[0]==0:check(name+f' {cc} sanitizer={san} execute',run([b],w),expected)
        check('successful checked write bytes',(w/'e4c-valid.txt').read_bytes()==b'hello')
        check('successful standard library write bytes',(w/'e4c-library.txt').read_bytes()==b'library')
        issue='    issue Fault carries\n        property message of type integer\n'
        other='    issue OtherFault carries\n        property message of type integer\n'
        pre='module Rejected contains\n'+issue+other+'    routine main of type action implements\n'
        recover='        recover taking err of type Fault then\n            show message from err\n'
        negative={
            'wrong-int-payload':(pre+'        raise Fault taking false\n','S0-T004'),
            'missing-int-payload':(pre+'        raise Fault\n','E4C-P001'),
            'wrong-rethrow-type':(pre+'        attempt\n            raise Fault taking 1\n        recover taking err of type Fault then\n            propagate OtherFault taking err\n','S0-T004'),
            'rethrow-raw-scalar':(pre+'        propagate Fault taking 7\n','S0-T004'),
            'missing-rethrow-payload':(pre+'        propagate Fault\n','E4C-P001'),
            'duplicate-handler':(pre+'        attempt\n            raise Fault taking 1\n'+recover+recover,'E4C-P002'),
            'outer-mutation':(pre+'        create mutable x of type integer set to 0\n        attempt\n            set x to 1\n'+recover,'E4B-P002'),
            'nested-outer-mutation':(pre+'        attempt\n            create mutable x of type integer set to 0\n            attempt\n                set x to 1\n            recover taking err of type Fault then\n                show message from err\n'+recover,'E4B-P002'),
            'expired-local-shadow':(pre+'        create mutable x of type integer set to 0\n        attempt\n            if true then\n                create mutable x of type integer set to 0\n            set x to 1\n'+recover,'E4B-P002'),
            'outer-move':(pre+'        create mutable x of type string set to "outer"\n        attempt\n            create y of type string set to move x\n'+recover,'E4B-P002'),
            'duplicate-test':('module Duplicate contains\n    suite Checks groups\n        test One checks\n            expect true\n        test One checks\n            expect true\n','E4C-P003'),
            'suite-plus-main':('module Duplicate contains\n    suite Checks groups\n        test One checks\n            expect true\n    routine main of type action implements\n        show "main"\n',None),
            'bad-suite-type':('module Bad contains\n    suite Checks groups\n        test One checks\n            expect 1\n','S0-T004'),
            'builtin-issue-shadow':('module Bad contains\n    issue FileReadFailure carries\n        property message of type integer\n    routine main of type action implements\n        show "x"\n',None),
            'checked-read-type':(pre+'        show read checked file at 7\n','S0-T004'),
            'checked-write-type':(pre+'        write checked file at "x" containing true\n','S0-T004'),
        }
        for i,(name,(raw,code)) in enumerate(negative.items()):
            src=w/f'bad{i}.idiom';c=w/f'bad{i}.c';src.write_text(raw);c.write_bytes(b'KEEP\n');q=run([exe,'emit',src,c],w)
            if name in ('outer-mutation','nested-outer-mutation','expired-local-shadow','outer-move'):
                check(name+' stable-storage requalification',storage_requalification(run,q,c,w,BS,FLAGS))
            else:check(name+' rejected with output preserved',q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and (code is None or q[2].split('|')[1]==code) and c.read_bytes()==b'KEEP\n')
        # Confirm ordinary file faults remain fatal, while checked faults are typed.
        for name,raw,expected in [
            ('ordinary','show read file at "missing.txt"',[70,'','IDIOM-RUNTIME-ERROR: cannot read file\n']),
            ('checked','show read checked file at "missing.txt"',[70,'','IDIOM-UNHANDLED-ISSUE: FileReadFailure: cannot read file\n'])]:
            src=w/(name+'.idiom');src.write_text('module Files contains\n    routine main of type action implements\n        '+raw+'\n');check(name+' file fault',run([exe,'run',src],w),expected)
        # Suite CLI and deterministic execution order.
        q=run([exe,'test',path/'suite.test.idiom'],w);check('native suite execution',q[0]==0 and q[1]=='addition\nsubtraction\nother\n' and '1/1 passed' in q[2])
        bad_suite=w/'bad.test.idiom';bad_suite.write_text('module SuiteFail contains\n    suite Checks groups\n        test Failure checks\n            expect false\n        test Unreached checks\n            show "wrong"\n');q=run([exe,'test',bad_suite,path/'suite.test.idiom'],w);check('failed suite does not stop later test programs',q[0]==1 and q[1]=='addition\nsubtraction\nother\n' and '1/2 passed' in q[2])
        # Independent object backend: 3 toolchain combinations, one shared runtime.
        for cc,san in [('gcc',False),('clang',False),('clang',True)]:
            dest=w/f'obj-{cc}-{san}'
            try:
                r=build(exe,path/'separate/main.idiom',dest,None,cc,san)
                check('independent issue ABI '+cc+str(san),run([dest/'program'],w),positives['separate/main.idiom'])
                q=run(['nm','-u',dest/'leaf-Faults/module.o'],w);check('library external issue transport '+cc+str(san),'U idiom_issue_raise_int' in q[1] and 'U idiom_issue_raise_bool' in q[1] and 'U idiom_issue_raise' in q[1])
                q=run(['nm','-u',dest/'application/module.o'],w);check('consumer external issue transport '+cc+str(san),'U idiom_issue_take_int' in q[1] and 'U idiom_issue_take_bool' in q[1] and 'U idiom_issue_matches' in q[1])
                q=run(['nm','-g','--defined-only',dest/'runtime/module.o'],w);check('one shared runtime '+cc+str(san),'T idiom_issue_raise_int' in q[1] and 'T idiom_issue_take_int' in q[1])
            except Exception as e:check('independent issue ABI '+cc+str(san),repr(e),'build success')
        graph=w/'collision';graph.mkdir();shutil.copy(path/'separate/Faults.idiom',graph/'Faults.idiom');shutil.copy(path/'separate/main.idiom',graph/'main.idiom');(graph/'main.idiom').write_text((graph/'main.idiom').read_text().replace('    routine main','    import helper from Other\n    routine main'));(graph/'Other.idiom').write_text('module Other contains\n    export helper\n    issue SharedFault carries\n        property message of type integer\n    routine helper of type calculation taking n of type integer giving back integer implements\n        give back n\n')
        try:build(exe,graph/'main.idiom',w/'collision-out',None,'gcc',False);collision=False
        except ValueError as e:collision='globally distinct issue names' in str(e)
        check('duplicate issue identity rejected by separate backend',collision and not (w/'collision-out').exists())
        # Validate typed interface output for all three scalar payload types.
        q=run([exe,'typed-interfaces','--library',path/'separate/Faults.idiom'],w)
        if q[0]==0:
            d=json.loads(q[1]);found={e['name']:e['signature']['properties'][0]['type']['name'] for m in d['modules'] for e in m['exports'] if e['category']=='issue'};check('typed scalar issue interface',found,{'SharedFault':'integer','TextFault':'string','FlagFault':'boolean'})
        else:check('typed scalar issue interface',q,[0,'',''])
    a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print('checks',sum(x['passed'] for x in rows),'/',len(rows));return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
