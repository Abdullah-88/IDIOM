"""Cross-milestone native integration tests; Python is test orchestration only."""
import argparse, json, os, re, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib')};env.pop('IDIOM_TIMINGS',None);env.pop('IDIOM_MODULE_DIAGNOSTICS',None)
rows=[]
def case(name,fn):
    try: fn(); rows.append({'case':name,'passed':True})
    except Exception as e: rows.append({'case':name,'passed':False,'error':repr(e)})
def call(*args,cwd=None,extra=None): return subprocess.run([str(exe),*map(str,args)],cwd=cwd,env={**env,**(extra or {})},capture_output=True,timeout=90)
def ok(r): assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
def bad(r,code=None): assert r.returncode!=0 and (code is None or code.encode() in r.stdout+r.stderr),(r.returncode,r.stdout,r.stderr)
with tempfile.TemporaryDirectory() as td:
    w=Path(td);pr=w/'project';pr.mkdir();ok(call('init','Demo',cwd=pr));src=pr/'src/main.idiom';helper=pr/'src/Helper.idiom'
    helper.write_text('module Helper contains\n    export compute\n    routine compute of type calculation taking x of type integer giving back integer implements\n        give back x plus 1\n')
    good='module Main contains\n    import compute from Helper\n    routine main of type action implements\n        create n of type integer set to compute taking 6\n        verify n is 7\n        show n\n';src.write_text(good)
    def project():
        ok(call('check','--ownership-required','--project',cwd=pr));r=call('run','--ownership-required','--project',cwd=pr);ok(r);assert r.stdout==b'7\n';ok(call('build','--ownership-required','--project',cwd=pr));r=subprocess.run([str(pr/'.idiom-build/program')],capture_output=True);ok(r);assert r.stdout==b'7\n';ok(call('clean',cwd=pr))
    case('E1/E3/E6 strict imported project check/build/run',project)
    def locked():
        ok(call('lock',cwd=pr));ok(call('check','--ownership-required','--project','--locked',cwd=pr));r=call('run','--ownership-required','--project','--locked',cwd=pr);ok(r);assert r.stdout==b'7\n';helper.write_text(helper.read_text().replace('plus 1','plus 2'))
        bad(call('check','--ownership-required','--project','--locked',cwd=pr),'E3B-LOCK002');bad(call('build','--ownership-required','--project','--locked',cwd=pr),'E3B-LOCK002');assert not (pr/'.idiom-build').exists();helper.write_text(helper.read_text().replace('plus 2','plus 1'))
    case('E3 dependency lock enforced and failed build not published',locked)
    def no_cache_bypass():
        ok(call('build','--cached',cwd=pr));ok(call('clean',cwd=pr));src.write_text((ROOT/'tests/e6b_cells/multi_handler.idiom').read_text());ok(call('check',cwd=pr));ok(call('build','--cached',cwd=pr));ok(call('clean',cwd=pr))
        for mode in ['check','build','run']:bad(call(mode,'--ownership-required','--project',cwd=pr),'E6B-ADM001');assert not (pr/'.idiom-build').exists()
        bad(call('build','--ownership-required','--project','--cached',cwd=pr),'S1-CLI001');src.write_text(good)
    case('E3/E6 strict path never accepts cached unchecked output',no_cache_bypass)
    def arguments():
        src.write_text((ROOT/'tests/e1/args.idiom').read_text());r=call('run','--ownership-required','--project','--','hello world','-x',cwd=pr);s=call('run','--ownership-required',src,'--','hello world','-x',cwd=pr);ok(r);ok(s);assert r.stdout==s.stdout;src.write_text(good)
    case('E1 project program arguments preserved',arguments)
    pos=ROOT/'tests/e6_n3/partial_restore.idiom';unsupported=ROOT/'tests/e6b_cells/multi_handler.idiom';suite=ROOT/'tests/e4c/suite.test.idiom'
    def tests():
        for mode in [[],['--individual'],['--list']]:
            ok(call('test','--ownership-required',*mode,'--timeout','20',pos));bad(call('test','--ownership-required',*mode,'--timeout','20',unsupported),'E6B-ADM001')
        r=call('test','--ownership-required','--select','Arithmetic.Addition',suite);ok(r);assert r.stdout==b'addition\n';r=call('test','--ownership-required','--list',suite);ok(r);assert len(r.stdout.splitlines())==3
    case('E4/E6 strict direct, individual, list and selected tests',tests)
    def discover():
        d=w/'discover';d.mkdir();(d/'a.test.idiom').write_bytes(unsupported.read_bytes());(d/'b.test.idiom').write_bytes(pos.read_bytes());r=call('test','--ownership-required','--discover',d);bad(r,'E6B-ADM001');assert b'partial restored' in r.stdout and b'1/2 passed' in r.stderr
    case('E4 strict discovery continues after rejected unit',discover)
    def malformed():
        bad(call('test','--ownership-required','--ownership-required',pos),'S1-CLI001');bad(call('check','--ownership-required','--project','--','bad',cwd=pr),'S1-CLI001')
    case('E1 invalid flag combinations rejected',malformed)
    def safeints():
        fixture=ROOT/'tests/e1_e7/safe_ints.idiom';out=w/'safe.c';ok(call('emit',fixture,out));
        for cc in ['gcc','clang']:
            r=call('run',fixture,extra={'IDIOM_CC':cc});ok(r);assert r.stdout==b'safe integers passed\n'
            binary=w/f'safe-{cc}';r=subprocess.run([cc,'-std=c99','-pedantic-errors','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-pthread','-I',env['IDIOM_RUNTIME_DIR'],str(out),'-o',str(binary)],capture_output=True);ok(r)
            r=subprocess.run([str(binary)],capture_output=True,env={**env,'ASAN_OPTIONS':'detect_leaks=0','UBSAN_OPTIONS':'halt_on_error=1'},timeout=30);ok(r);assert r.stdout==b'safe integers passed\n' and not r.stderr
    case('E2/E5 checked arithmetic and optional list lookup; GCC/Clang ASan+UBSan',safeints)
    def arithmetic_matrix():
        values=[-2**63,-2**63+1,-3037000500,-2,-1,0,1,2,3037000500,2**63-2,2**63-1]
        expected=[]
        def bounded(x): return str(x) if -2**63<=x<2**63 else 'absent'
        for lhs in values:
            for rhs in values:
                expected.extend([bounded(lhs+rhs),bounded(lhs-rhs),bounded(lhs*rhs)])
                if rhs==0 or (lhs==-2**63 and rhs==-1):expected.extend(['absent','absent'])
                else:
                    q=abs(lhs)//abs(rhs)*(-1 if (lhs<0)!=(rhs<0) else 1)
                    expected.extend([str(q),str(lhs-q*rhs)])
        want=('\n'.join(expected)+'\n').encode()
        fixture=ROOT/'tests/e1_e7/arithmetic_matrix.idiom';out=w/'matrix.c';ok(call('emit',fixture,out))
        for cc in ['gcc','clang']:
            r=call('run',fixture,extra={'IDIOM_CC':cc});ok(r);assert r.stdout==want
            binary=w/f'matrix-{cc}';r=subprocess.run([cc,'-std=c99','-pedantic-errors','-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-pthread','-I',env['IDIOM_RUNTIME_DIR'],str(out),'-o',str(binary)],capture_output=True);ok(r)
            r=subprocess.run([str(binary)],capture_output=True,env={**env,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'},timeout=30);ok(r);assert r.stdout==want and not r.stderr
    case('E2/E5 605 arithmetic oracle comparisons on four native/sanitizer lanes',arithmetic_matrix)
    def recursive_optional():
        fixture=ROOT/'tests/e1_e7/recursive_optional.idiom'
        for cc in ['gcc','clang']:
            r=call('run',fixture,extra={'IDIOM_CC':cc});ok(r);assert r.stdout==b'recursive optional passed\n'
    case('E2 recursive optional positive executable replacement for obsolete negative',recursive_optional)
    def recovery():
        source=w/'recovery.idiom';source.write_text('module RecoveryNow contains\n    issue Fault carries\n        property message of type integer\n    routine main of type action implements\n        create mutable x of type integer set to 0\n        create mutable payload of type string set to "before"\n        attempt\n            set x to 7\n            create taken of type string set to move payload\n            verify taken is "before"\n            raise Fault taking 9\n        recover taking err of type Fault then\n            verify x is 7\n            verify message from err is 9\n        show x\n')
        for cc in ['gcc','clang']:
            r=call('run','--ownership-required',source,extra={'IDIOM_CC':cc});ok(r);assert r.stdout==b'7\n'
    case('E4/E6 current protected mutation and move semantics',recovery)
    def timings():
        normal=call('run',pos);timed=call('run',pos,extra={'IDIOM_TIMINGS':'1'});ok(normal);ok(timed);assert normal.stdout==timed.stdout and not normal.stderr;matches=re.findall(rb'^idiom timing: (frontend|c99|program) ([0-9]+\.[0-9]{3}) ms status=0$',timed.stderr,re.M);assert [x[0] for x in matches]==[b'frontend',b'c99',b'program'];assert all(float(x[1])>=0 for x in matches)
        r=call('check','--ownership-required',unsupported,extra={'IDIOM_TIMINGS':'1'});bad(r,'E6B-ADM001');assert b'frontend' in r.stderr and b'status=2' in r.stderr and b'c99' not in r.stderr
    case('E7 opt-in phase timings preserve output and rejection',timings)
result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));raise SystemExit(result['cases']!=result['passed'])
