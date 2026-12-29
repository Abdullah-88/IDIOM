"""Native recovery/aggregate ownership admission tests; no compiler fallback."""
from __future__ import annotations
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS
from .e6b_completion_screen import validate_graph, exception_order

CASES={
    'aggregate_mutation': [((), '2\n1\n3\n')],
    'branch_local_move': [((), 'local\n7\nrecovered\n'), (('arg',), 'local\nretained\n')],
    'exclusive_mutation': [((), '3\n2\n6\n')],
    'loan_exit': [((), 'safe\n2\n')],
    'nested_recovery': [((), 'safe\n2\n')],
    'exception_order': [((), 'caught first\nsecond\ncaught second\n')],
}
NEG={'negative_outer_move':'E4B-P002','negative_outer_mutation':'E4B-P002','negative_shared_mutation':'S0-B002'}

def run(*args):
    p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=60,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
    return p.returncode,p.stdout,p.stderr

def main():
    a=argparse.ArgumentParser();a.add_argument('--compiler',type=Path,required=True);a.add_argument('--parent',type=Path,required=True);a.add_argument('--output',type=Path,required=True);args=a.parse_args();exe=args.compiler.resolve();parent=args.parent.resolve();rows=[]
    def ck(case, name, actual, expected):
        ok=actual==expected;rows.append(dict(case=case,check=name,observed=actual,expected=expected,passed=ok));print(('PASS' if ok else 'FAIL'),case,name,flush=True);return ok
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp)
        for case,expected_runs in CASES.items():
            src=ROOT/('tests/e6b_completion' if case=='exception_order' else 'tests/e6b_recovery')/(case+'.idiom');old=w/(case+'-parent.c');new=w/(case+'.c');report=w/(case+'.json')
            p=run(parent,'emit',src,old);q=run(exe,'emit',src,new)
            if not ck(case,'parent acceptance',p,(0,'','')):continue
            if not ck(case,'candidate acceptance',q,p):continue
            ck(case,'C99 byte parity',old.read_bytes()==new.read_bytes(),True)
            if ck(case,'semantic report',run(exe,'semantic','--expressions',src,report),(0,'','')):
                r=json.loads(report.read_text());ck(case,'mandatory ordinary gate',r['operation_cfg']['ordinary_gate'],True)
                try:
                    validate_graph(r)
                    if case=='exception_order':exception_order(r)
                    ck(case,'operation graph',True,True)
                except (AssertionError,KeyError) as err:ck(case,'operation graph',str(err),True)
                if case in ('loan_exit','nested_recovery'):
                    l=r['lexical_loans'][0];ck(case,'exceptional loan exit',any(bool(r['edges'][i]['issue']) for i in l['exit_edges']),True)
            for cc,extra in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
                binary=w/(case+'-'+cc)
                if ck(case,cc+' user build',run(cc,*FLAGS,*extra,'-I',BS/'user_runtime',new,'-o',binary),(0,'','')):
                    for argv,expected in expected_runs:ck(case,cc+' runtime '+repr(argv),run(binary,*argv),(0,expected,''))
        for case,diagnostic in NEG.items():
            src=ROOT/'tests/e6b_recovery'/(case+'.idiom');old=w/(case+'-old.c');new=w/(case+'.c');p=run(parent,'emit',src,old);q=run(exe,'emit',src,new)
            ck(case,'legacy rejection',p[0]==2 and diagnostic in p[2],True);ck(case,'candidate diagnostic parity',q,p);ck(case,'no emitted C',not new.exists(),True)
    result={'compiler':str(exe),'parent':str(parent),'passed':sum(r['passed'] for r in rows),'checks':len(rows),'rows':rows};args.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())
