"""Direct negative controls for the native ordinary-value gate.

Extract the exact gate solver and its transitive source dependencies from
compiler.idiom. Build the slice using the supplied native compiler. Synthetic
AST/edge/event cases bypass the old validator, not the new solver. This is
verification code, never a production compilation or fallback path.
"""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS


def case(name, nodes, edges, events, expected):
    # AST IDs are scanner pre-order positions. Names are test-only labels.
    ids={}; counter=0
    def encode(n):
        nonlocal counter
        counter+=1
        if isinstance(n,dict):
            if '_id' in n:ids[n['_id']]=counter-1
            return {k:encode(v) for k,v in n.items() if k!='_id'}
        if isinstance(n,list):return [encode(v) for v in n]
        return n
    # Body is index 1; every represented operation has a lexical parent.
    raw=encode({'body':nodes}); assert counter>1
    conv=lambda n:ids[n] if isinstance(n,str) else n
    statements=[f'        create tree of type NodeTree set to scan_tree taking {json.dumps(json.dumps(raw,separators=(",",":")))}',
        '        create mutable ops of type list of E6Edge set to empty list of E6Edge',
        '        create mutable events of type list of E6BEvent set to empty list of E6BEvent']
    def num(n):return str(n) if n>=0 else f'negative {-n}'
    for edge in edges:
        a,b,*issue=edge;ek='exception' if issue else 'next'; issue=issue[0] if issue else ''
        statements.append(f'        append e6a_edge taking 1 and {num(conv(a))} and {num(conv(b))} and "{ek}" and "{issue}" into ops')
    for t,at,k in events:statements.append(f'        append e6b_gate_access taking {conv(t)} and {conv(at)} and "{k}" into events')
    statements += ['        create v of type E6BValue set to build E6BValue providing','            owner as 1',f'            decl as {ids["decl"]}','            scope_id as 1','            name as "resource"','            typ as "string"','            role as "local"','        give back e6b_gate_flow taking items from tree and ops and events and v']
    return name, '\n'.join([f'    routine probe_{name} of type calculation taking dummy of type integer giving back string implements',*statements,'']), expected


def node(n,body=None):
    x={'_id':n,'node':'Synthetic','line':1,'col':1}
    if body is not None:x['body']=body
    return x


def make_cases():
    D=lambda:node('decl'); N=lambda *s:[node(x) for x in s]
    ev=lambda *xs:[('decl','decl','initialize'),*[('decl',n,k) for n,k in xs]]
    def chain(*xs):return list(zip((-3,*xs),(*xs,-1)))
    OWN='IDIOM-S1|E6B-OWN001|1|1'; LOAN='IDIOM-S1|E6B-LOAN001|1|1'
    yield case('live',[D(),*N('read')],chain('decl','read'),ev(('read','read')),'')
    yield case('moved',[D(),*N('move','read')],chain('decl','move','read'),ev(('move','move'),('read','read')),OWN)
    yield case('restore',[D(),*N('move','reset','read')],chain('decl','move','reset','read'),ev(('move','move'),('reset','reset'),('read','read')),'')
    yield case('branch_merge',[D(),*N('branch','move','read')],[(-3,'decl'),('decl','branch'),('branch','move'),('branch','read'),('move','read'),('read',-1)],ev(('move','move'),('read','read')),OWN)
    yield case('branch_restore',[D(),*N('branch','move','reset','read')],[(-3,'decl'),('decl','branch'),('branch','move'),('branch','reset'),('move','reset'),('reset','read'),('read',-1)],ev(('move','move'),('reset','reset'),('read','read')),'')
    yield case('loop_move',[D(),*N('header','move','end')],[(-3,'decl'),('decl','header'),('header','move'),('move','header'),('header','end'),('end',-1)],ev(('header','read'),('move','move')),OWN)
    yield case('loop_reset',[D(),*N('header','move','reset','end')],[(-3,'decl'),('decl','header'),('header','move'),('move','reset'),('reset','header'),('header','end'),('end',-1)],ev(('header','read'),('move','move'),('reset','reset')),'')
    yield case('exception_before',[D(),*N('call','move','read')],[(-3,'decl'),('decl','call'),('call','move'),('move',-1),('call','read','Failure'),('read',-1)],ev(('move','move'),('read','read')),'')
    yield case('exception_after',[D(),*N('move','call','read')],[(-3,'decl'),('decl','move'),('move','call'),('call',-1),('call','read','Failure'),('read',-1)],ev(('move','move'),('read','read')),OWN)
    yield case('exception_merge',[D(),*N('callA','move','callB','read')],[(-3,'decl'),('decl','callA'),('callA','move'),('move','callB'),('callB',-1),('callA','read','Failure'),('callB','read','Failure'),('read',-1)],ev(('move','move'),('read','read')),OWN)
    yield case('failed_reset',[D(),*N('move','reset','read')],[(-3,'decl'),('decl','move'),('move','reset'),('reset',-1),('reset','read','Failure'),('read',-1)],ev(('move','move'),('reset','reset'),('read','read')),OWN)
    for name,bkind,akind,expected in [('shared_reset','borrow-shared','reset',LOAN),('exclusive_reset','borrow-exclusive','reset',''),('exclusive_move','borrow-exclusive','move',LOAN),('shared_read','borrow-shared','read','')]:
        yield case(name,[D(),node('borrow',[node('access')]),node('after')],chain('decl','borrow','access','after'),ev(('borrow',bkind),('access',akind)),expected)
    for name,bkind,expected in [('shared_nested','borrow-shared',''),('exclusive_nested','borrow-exclusive',LOAN)]:
        yield case(name,[D(),node('borrow',[node('nested',[node('read')])]),node('after')],chain('decl','borrow','nested','read','after'),ev(('borrow','borrow-shared'),('nested',bkind),('read','read')),expected)
    yield case('loan_exit',[D(),node('borrow',[node('access')]),node('after')],chain('decl','borrow','access','after'),ev(('borrow','borrow-shared'),('access','read'),('after','reset')),'')
    yield case('unreachable',[D(),*N('move','read')],[(-3,'decl'),('decl',-1),('move','read'),('read',-1)],ev(('move','move'),('read','read')),'')
    yield case('mutate_live',[D(),*N('mutate')],chain('decl','mutate'),ev(('mutate','mutate')),'')
    yield case('mutate_moved',[D(),*N('move','mutate')],chain('decl','move','mutate'),ev(('move','move'),('mutate','mutate')),OWN)
    yield case('mutate_merge',[D(),*N('branch','move','mutate')],[(-3,'decl'),('decl','branch'),('branch','move'),('branch','mutate'),('move','mutate'),('mutate',-1)],ev(('move','move'),('mutate','mutate')),OWN)
    for name,bkind,expected in [('shared_mutate','borrow-shared',LOAN),('exclusive_mutate','borrow-exclusive','')]:
        yield case(name,[D(),node('borrow',[node('mutate')]),node('after')],chain('decl','borrow','mutate','after'),ev(('borrow',bkind),('mutate','mutate')),expected)
    yield case('exception_loan_exit',[D(),node('borrow',[node('call')]),node('handler')],[(-3,'decl'),('decl','borrow'),('borrow','call'),('call',-1),('call','handler','Failure'),('handler',-1)],ev(('borrow','borrow-shared'),('handler','mutate')),'')
    yield case('exception_merge_reset',[D(),*N('callA','move','callB','handler','read')],[(-3,'decl'),('decl','callA'),('callA','move'),('move','callB'),('callB','handler','Failure'),('callA','handler','Failure'),('callB',-1),('handler','read'),('read',-1)],ev(('move','move'),('handler','reset'),('read','read')),'')
    yield case('exception_merge_mutate',[D(),*N('callA','move','callB','handler')],[(-3,'decl'),('decl','callA'),('callA','move'),('move','callB'),('callB','handler','Failure'),('callA','handler','Failure'),('callB',-1),('handler',-1)],ev(('move','move'),('handler','mutate')),OWN)
    yield case('absent_read',[node('read'),D()],chain('read','decl'),ev(('read','read')),OWN)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--compiler',required=True,type=Path);ap.add_argument('--output',required=True,type=Path);ap.add_argument('--keep-source',type=Path);a=ap.parse_args();exe=a.compiler.resolve()
    s=(ROOT/'idiom/compiler.idiom').read_text();blocks=re.split(r'(?m)(?=^    (?:routine|blueprint) )',s)[1:];defs={re.match(r'    (?:routine|blueprint) (\w+)',b)[1]:b for b in blocks}
    needed={'e6b_gate_flow','e6b_gate_access','e6a_edge','scan_tree'};old=-1
    while old!=len(needed):
        old=len(needed)
        for n in list(needed):needed|={w for w in re.findall(r'\b\w+\b',defs[n]) if w in defs and w!='main'}
    cases=list(make_cases());probe='module GateProbe contains\n'+''.join(b for b in blocks if re.match(r'    (?:routine|blueprint) (\w+)',b)[1] in needed)+'\n'.join(c[1] for c in cases)+'    routine main of type action implements\n'+''.join(f'        show "case:{name}"\n        show probe_{name} taking 0\n' for name,_,_ in cases)
    if a.keep_source:a.keep_source.write_text(probe)
    receipt={'dependencies':{n:hashlib.sha256(defs[n].encode()).hexdigest() for n in sorted(needed)},'source_sha256':hashlib.sha256(probe.encode()).hexdigest(),'lanes':[]}
    with tempfile.TemporaryDirectory() as td:
        w=Path(td);src=w/'probe.idiom';c=w/'probe.c';src.write_text(probe)
        q=subprocess.run([exe,'emit',src,c],capture_output=True,text=True,timeout=120);assert q.returncode==0,(q.stdout,q.stderr)
        for cc in ('gcc','clang'):
            binary=w/cc;q=subprocess.run([cc,*FLAGS,'-O1','-I',str(BS/'user_runtime'),c,'-o',binary],capture_output=True,text=True,timeout=90);assert q.returncode==0,(q.stdout,q.stderr)
            q=subprocess.run([binary],capture_output=True,text=True,timeout=40);assert q.returncode==0,(q.stdout,q.stderr)
            lines=q.stdout.splitlines();actual=[lines[i+1] for i,line in enumerate(lines) if line.startswith('case:')];assert len(actual)==len(cases),(actual,len(cases))
            rows=[{'case':n,'expected':expected,'actual':got,'pass':expected==got} for (n,_,expected),got in zip(cases,actual)]
            receipt['lanes'].append({'cc':cc,'passed':sum(x['pass'] for x in rows),'cases':len(rows),'rows':rows})
    a.output.write_text(json.dumps(receipt,indent=2)+'\n');print([(r['cc'],r['passed'],r['cases']) for r in receipt['lanes']]);print('failures:',[x for r in receipt['lanes'] for x in r['rows'] if not x['pass']]);return int(any(r['passed']!=r['cases'] for r in receipt['lanes']))

if __name__=='__main__':raise SystemExit(main())
