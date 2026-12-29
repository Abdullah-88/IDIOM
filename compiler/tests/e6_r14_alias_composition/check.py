#!/usr/bin/env python3
"""Native compilation, strict ownership replay, execution, and fail-closed negatives."""
import json, os, subprocess, sys
from pathlib import Path
from replay import replay
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]; C=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]).resolve(); OUT.mkdir(parents=True,exist_ok=True)
ENV={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'ASAN_OPTIONS':os.environ.get('ASAN_OPTIONS','detect_leaks=1:halt_on_error=1'),'UBSAN_OPTIONS':'halt_on_error=1'}
rows=[]
def run(args, expected=0):
    p=subprocess.run(list(map(str,args)),env=ENV,capture_output=True,text=True,timeout=120)
    assert p.returncode==expected,(args,p.returncode,p.stdout[-1000:],p.stderr[-1000:]);return p
def check(name, f):
    try: row={'name':name,'passed':True,**f()}
    except Exception as e: row={'name':name,'passed':False,'error':repr(e)}
    rows.append(row);print(row,flush=True)
    (OUT/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
positive={'independent':('8\n17\n',3,1),'shared_chain':('12\n',3,2),'recovery':('7\n',3,1),'shared_field':('3\n',2,1)}
for name,(expected,loans,reborrows) in positive.items():
    def pos(name=name,expected=expected,loans=loans,reborrows=reborrows):
        src=HERE/(name+'.idiom'); c=OUT/(name+'.c'); strict=OUT/(name+'-strict.c'); graph=OUT/(name+'.json')
        run([C,'emit',src,c]);run([C,'emit','--ownership-required',src,strict]);assert c.read_bytes()==strict.read_bytes()
        run([C,'semantic','--ownership-required',src,graph]); stats=replay(json.loads(graph.read_text())); assert stats['named_loans']==loans and stats['reborrows']==reborrows,stats
        lanes=0
        for cc in ('gcc','clang'):
            for opt in (['-O2'],['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']):
                exe=OUT/(name+'-'+cc+'-'+str(lanes));run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',ROOT/'bootstrap/user_runtime',*opt,c,'-o',exe]); p=run([exe]);assert p.stdout==expected and not p.stderr,(p.stdout,p.stderr,expected);exe.unlink();lanes+=1
        return {**stats,'execution_lanes':lanes}
    check(name,pos)
a=(HERE/'independent.idiom').read_text();b=(HERE/'shared_chain.idiom').read_text();r=(HERE/'recovery.idiom').read_text()
negative={
 'direct-outer-root':(a.replace('set first_loan to first_loan plus 2','show first_value'),'E6B-ALIAS001'),
 'duplicate-root':(a.replace('exclusive second_value as second_loan','exclusive first_value as second_loan'),'E6B-ALIAS001'),
 'suspended-second':(a.replace('set child_loan to child_loan plus 4','show second_loan'),'E6B-ALIAS001'),
 'direct-second-root':(a.replace('set child_loan to child_loan plus 4','show second_value'),'E6B-ALIAS001'),
 'shared-upgrade':(b.replace('borrow reader_loan as child_loan within','exclusive reader_loan as child_loan guarding'),'E6B-ALIAS001'),
 'shared-parent-suspended':(b.replace('verify child_loan is 9','show reader_loan'),'E6B-ALIAS001'),
 'shared-grandparent-suspended':(b.replace('verify child_loan is 9','show writer_loan'),'E6B-ALIAS001'),
 'shared-child-write':(b.replace('verify child_loan is 9','set child_loan to 3'),'S0-B002'),
 'recovery-child-expired':(r.replace('verify independent_reader is 5','verify child_reader is 5'),'E6B-ALIAS001'),
 'skip-parent':(a.replace('exclusive second_loan as child_loan','exclusive first_loan as child_loan'),'E6B-ALIAS001'),
 'outer-interpolation':(a.replace('set child_loan to child_loan plus 4','show interpolate "{first_value}"'),'E6B-ALIAS001'),
 'escaped-independent':(a.replace('verify second_loan is 17','create escaped of type integer set to first_loan'),'E6B-ALIAS001'),
}
for name,(src,diag) in negative.items():
    def neg(name=name,src=src,diag=diag):
        s=OUT/(name+'.idiom');s.write_text(src);c=OUT/(name+'.c')
        for mode in ([],['--ownership-required']):
            c.unlink(missing_ok=True);p=run([C,'emit',*mode,s,c],2);assert diag in p.stderr+p.stdout and not c.exists(),(diag,p.stdout,p.stderr)
        return {'negative_lanes':2}
    check(name,neg)
sys.exit(not all(r['passed'] for r in rows))
