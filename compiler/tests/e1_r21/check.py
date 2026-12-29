#!/usr/bin/env python3
"""Concrete interpolation purity and namespace regression. Python only drives native compiler and C toolchains."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();P=a.parent.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2]
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*cmd):
 try:
  q=subprocess.run(list(map(str,cmd)),env=E,capture_output=True,text=True,timeout=120);return q.returncode,q.stdout,q.stderr
 except subprocess.TimeoutExpired:return 124,'','timeout'
def check(n,ok,detail=None):
 rows.append(dict(case=n,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(n,'PASS' if ok else 'FAIL',detail if not ok else '',flush=True)
def interp(x):return 'show interpolate '+json.dumps('{'+x+'}',ensure_ascii=False)
def module(body,stmts,imports=''):return 'module Probe contains\n'+imports+body+'    routine main of type action implements\n'+''.join('        '+x+'\n' for x in stmts)
identity='''    routine identity of type calculation generic over T taking val of type T giving back T implements
        give back val
    routine chained of type calculation generic over T taking val of type T giving back T implements
        give back identity taking val
'''
aggregate='''    blueprint Parcel defines
        property number of type integer
        property labelText of type string
    routine makeParcel of type calculation taking n of type integer giving back Parcel implements
        give back build Parcel providing
            number as n
            labelText as "item"
    routine readParcel of type calculation taking n of type integer giving back integer implements
        create parcel of type Parcel set to makeParcel taking n
        give back number from parcel
    routine listMake of type calculation taking n of type integer giving back list of integer implements
        give back list of integer containing n
    routine listRead of type calculation taking n of type integer giving back integer implements
        create vals of type list of integer set to listMake taking n
        give back item at index 0 in vals
'''
impure='''    routine noisy of type calculation generic over T taking val of type T giving back T implements
        show val
        give back val
'''
(O/'Alpha.idiom').write_text('''module Alpha contains
    export calc
    export genericCalc
    export noisy
    export entry
    routine calc of type calculation taking n of type integer giving back integer implements
        give back n plus 10
    routine genericCalc of type calculation generic over T taking val of type T giving back T implements
        give back val
    routine hidden of type calculation taking n of type integer giving back integer implements
        give back n plus 100
    routine entry of type calculation taking n of type integer giving back integer implements
        give back hidden taking n
    routine noisy of type calculation taking n of type integer giving back integer implements
        show n
        give back n
''')
(O/'Beta.idiom').write_text('''module Beta contains
    export calc
    routine calc of type calculation taking n of type integer giving back integer implements
        give back n times 2
''')
imports='    import calc from Alpha as A\n    import calc from Beta as B\n    import genericCalc from Alpha as A\n    import noisy from Alpha as A\n    import entry from Alpha as A\n'
fixtures={
 'generic':(module(identity,[interp('identity taking 42'),interp('identity taking true'),interp('chained taking "hello"')]),'42\ntrue\nhello\n'),
 'aggregate':(module(aggregate,[interp('readParcel taking 37'),interp('listRead taking 91')]),'37\n91\n'),
 'generic-aggregate':(module(identity+aggregate.replace('give back number from parcel','create result of type Parcel set to identity taking parcel\n        give back number from result'),[interp('readParcel taking 88')]),'88\n'),
 'qualified':(module('',[interp('calc from A taking 1'),interp('calc from B taking 7'),interp('genericCalc from A taking "hello"'),interp('entry from A taking 5'),interp('"calc from B taking 7 { }"'), 'show interpolate "{{calc from A taking 5}} {calc from B taking 4}"'],imports),'11\n14\nhello\n105\ncalc from B taking 7 { }\n{calc from A taking 5} 8\n'),
 'unqualified':(module('',[interp('calc taking 5'),interp('genericCalc taking true')],'    import calc from Alpha\n    import genericCalc from Alpha\n'),'15\ntrue\n'),
}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime']
for n,(src,want) in fixtures.items():
 s=O/(n+'.idiom');s.write_text(src);c=O/(n+'.c');q=run(C,'emit',s,c);check(n+' emit',q[0]==0,q)
 old=O/(n+'-old.c');qold=run(P,'emit',s,old);check(n+' baseline rejects',qold[0]==2,qold)
 if q[0]:continue
 strict=O/(n+'-strict.c');q=run(C,'emit','--ownership-required',s,strict);check(n+' strict parity',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 for lane,cc,opts in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  b=O/(n+'-'+lane);q=run(cc,*flags,*opts,c,'-o',b);check(n+' '+lane+' build',q[0]==0,q)
  if q[0]==0:
   q=run(b);check(n+' '+lane+' run',q==(0,want,''),{'actual':q,'expected':want})
negative={
 'generic-hidden-effect':module(impure,[interp('noisy taking 1')]),
 'aggregate-output':module(aggregate,[interp('makeParcel taking 1')]),
 'aggregate-hidden-effect':module(aggregate.replace('give back build Parcel','show n\n        give back build Parcel'),[interp('readParcel taking 1')]),
 'ambiguous':module('',[interp('calc taking 1')],imports),
 'private-unqualified':module('',[interp('hidden taking 1')],imports),
 'private-qualified':module('',[interp('hidden from A taking 1')],imports),
 'bad-qualifier':module('',[interp('calc from Unknown taking 1')],imports),
 'imported-impure':module('',[interp('noisy from A taking 1')],imports),
 'nonimported':module('',[interp('noisy taking 1')],'    import calc from Alpha\n'),
 'wrong-generic-arguments':module(identity,[interp('identity taking 1 and 2')]),
 'encoded-placeholder':module('', ['show interpolate "\\u{7b}hidden taking 1}"'],imports),
}
for n,src in negative.items():
 s=O/(n+'.idiom');s.write_text(src)
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,s,c);check(n+' '+mode,q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and c.read_text()=='KEEP\n',q)
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
