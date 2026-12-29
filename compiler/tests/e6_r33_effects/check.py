#!/usr/bin/env python3
"""Canonical routine closure + owned local move; no legacy fallback on admission."""
import json, os, subprocess, sys
from pathlib import Path
C,P,O=map(lambda s:Path(s).resolve(),sys.argv[1:4]);O.mkdir(parents=True,exist_ok=True)
F=Path(__file__).resolve().parent; R=F.parents[1];sys.path.insert(0,str(R))
from idiom.operation_ownership_diff import compare
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):
    try:
        q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=E,timeout=120);return [q.returncode,q.stdout,q.stderr]
    except subprocess.TimeoutExpired:return [124,'','timeout']
def ck(name,ok,detail=None):
    rows.append(dict(case=name,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL',str(detail)[:350] if not ok else '',flush=True)
for name,want in [('local-string','caller/caller\ncaller\n'),('local-list','13\n1\n'),('local-record','changed\noriginal\n'),('recursive','first/second\nfirst/second\n'),('imports/positive','first/second\n')]:
    f=F/(name+'.idiom'); stem=name.replace('/','-'); c=O/(stem+'.c');s=O/(stem+'-strict.c');report=O/(stem+'.json')
    q=run(P,'check',f);ck(name+' R32 reject',q[0]==2 and 'S0-P004' in q[2],q)
    q=run(C,'emit',f,c);ck(name+' ordinary',q==[0,'',''],q)
    q=run(C,'emit','--ownership-required',f,s);ck(name+' strict parity',q==[0,'',''] and c.exists() and c.read_bytes()==s.read_bytes(),q)
    if q[0]:continue
    q=run(C,'semantic','--ownership-required',f,report)
    try:
        assert q[0]==0,q
        j=json.loads(report.read_text());r=compare(j);assert r['complete'] and r['native_states_matched'] and not r['violations'],r
        assert any(a.get('kind')=='move' for a in j.get('accesses',[])) or '"move"' in report.read_text()
        ck(name+' independent ownership replay',True,dict(states=r['state_comparisons']))
    except Exception as exc:ck(name+' independent ownership replay',False,repr(exc))
    for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
        b=O/(stem+'-'+cc);q=run(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*flags,'-I',R/'bootstrap/user_runtime',s,'-o',b);ck(name+' '+cc+' build',q[0]==0,q)
        if not q[0]:q=run(b);ck(name+' '+cc+' run',q==[0,want,''],q)
for name,diag in [('parameter-move','S0-P004'),('placeholder-move','S0-P004'),('after-move','S0-T013'),('hidden-effect','S0-P004'),('fallback','E6B-ADM001'),('imports/negative','S0-P004')]:
    for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
        out=O/(name.replace('/','-')+'-'+mode+'.c');out.write_text('KEEP\n');q=run(C,'emit',*opts,F/(name+'.idiom'),out);ck(name+' '+mode+' reject',q[0]==2 and q[1]=='' and diag in q[2] and out.read_text()=='KEEP\n',q)
# A successful proof cannot be reused for a different canonical routine (including a recursive effect).
for n in ['hidden-output','recursive-effect']:
    f=R/'tests/e1_r24'/(n+'.idiom');q=run(C,'check','--ownership-required',f);ck(n+' inherited rejection',q[0]==2 and 'S0-P004' in q[2],q)
print(f'{sum(r["passed"] for r in rows)}/{len(rows)}',flush=True);raise SystemExit(not all(r['passed'] for r in rows))
