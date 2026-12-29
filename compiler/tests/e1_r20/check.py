#!/usr/bin/env python3
"""Native interpolation admission, Unicode and failure-safe publication tests."""
import argparse,json,os,subprocess,random
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();P=a.parent.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2]
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*cmd):
 q=subprocess.run(list(map(str,cmd)),env=E,capture_output=True,text=True,timeout=120);return q.returncode,q.stdout,q.stderr
def check(n,ok,detail=None):
 rows.append(dict(case=n,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(n,'PASS' if ok else 'FAIL',detail if not ok else '',flush=True)
main='    routine main of type action implements\n'
def module(body,stmts):return 'module E1Interpolation contains\n'+body+main+''.join('        '+x+'\n' for x in stmts)
def interp(x):return 'show interpolate '+json.dumps('{'+x+'}',ensure_ascii=False)
base='''    routine twice of type calculation taking n of type integer giving back integer implements
        give back n times 2
    routine chain of type calculation taking n of type integer giving back integer implements
        create v of type integer set to twice taking n
        give back v plus 1
    routine sumPair of type calculation taking a of type integer and b of type integer giving back integer implements
        give back a plus b
    routine countdown of type calculation taking n of type integer giving back integer implements
        if n is 0 then
            give back 0
        create prev of type integer set to n minus 1
        create rest of type integer set to countdown taking prev
        give back n plus rest
    routine chooseText of type calculation taking flag of type boolean and label of type string giving back string implements
        if flag then
            give back label
        otherwise
            give back "no"
'''
fixtures={'calls':(module(base,[interp('twice taking 21'),interp('chain taking 20'),interp('sumPair taking 3 and 8'),interp('countdown taking 10'),interp('chooseText taking true and "é😀"')]),'42\n41\n11\n55\né😀\n')}
strings=['é','中','😀','{🙂}','\U0010ffff','é中😀','"quoted"','a\\b']
# Use source spelling with proper IDIOM escaping for the inner literals. Raw Unicode is passed unmodified.
fixtures['unicode']=(module('',[interp(json.dumps(x,ensure_ascii=False)) for x in strings]+[interp('\"a\\u{7f}b\"'),interp('\"\\u{85}\"'),interp('\"\\u{2028}\"')]),''.join(x+'\n' for x in strings)+'a\u007fb\n\u0085\n\u2028\n')
rng=random.Random(20);nums=[rng.randrange(-10000,10000) for _ in range(40)];fixtures['differential']=(module(base,[interp('chain taking '+(str(n) if n>=0 else 'negative '+str(-n))) for n in nums]),''.join(str(n*2+1)+'\n' for n in nums))
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime']
for n,(src,want) in fixtures.items():
 s=O/(n+'.idiom');s.write_text(src);c=O/(n+'.c');q=run(C,'emit',s,c);check(n+' emit',q[0]==0,q)
 if q[0]:continue
 old=O/(n+'-old.c');q=run(P,'emit',s,old);check(n+' baseline rejects',q[0]==2,q)
 strict=O/(n+'-strict.c');q=run(C,'emit','--ownership-required',s,strict);check(n+' strict parity',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 for lane,cc,opts in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  b=O/(n+'-'+lane);q=run(cc,*flags,*opts,c,'-o',b);check(n+' '+lane+' build',q[0]==0,q)
  if q[0]==0:
   q=run(b);check(n+' '+lane+' run',q==(0,want,''),{'actual':q,'expected':want})
impure='''    routine noisy of type calculation taking n of type integer giving back integer implements
        show n
        give back n
    routine indirect of type calculation taking n of type integer giving back integer implements
        give back noisy taking n
    routine readIt of type calculation taking name of type string giving back string implements
        give back read file at name
    routine act of type action taking n of type integer implements
        show n
'''
negative={'direct-io':module(impure,[interp('noisy taking 1')]),'transitive-io':module(impure,[interp('indirect taking 1')]),'read-file':module(impure,[interp('readIt taking "secret"')]),'action':module(impure,[interp('act taking 1')]),'unknown':module(base,[interp('unknown taking 2')]),'wrong-type':module(base,[interp('twice taking "bad"')]),'move':module(base,['create n of type integer set to 1',interp('move n')]),'extra-argument':module(base,[interp('twice taking 1 and 2')]),'direct-read':module('',[interp('read file at "secret"')]),'comment':module('',[interp('1 -- comment')]),'brace':module('', ['show interpolate "{1"'])}
for n,src in negative.items():
 s=O/(n+'.idiom');s.write_text(src)
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,s,c);check(n+' '+mode,q[0]==2 and not q[1] and q[2].startswith('IDIOM-S1|') and c.read_text()=='KEEP\n',q)
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
