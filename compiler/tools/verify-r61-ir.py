#!/usr/bin/env python3
"""Check the projection of R61 typed decisions onto the native slot trace.
The report is a traversal of both arms, not a sequence of runtime states.
The verifier checks per-operation transitions and cross-routine signatures.
It does not infer whether an omitted source operation should have existed.
"""
import json,re,sys
from collections import deque
from pathlib import Path

def require(ok,reason):
    if not ok:raise ValueError(reason)

def verify(report):
    require(report['format'] in ('IDIOM-FILE-IR-1','IDIOM-TCP-IR-1') and
            report['executable_admission'] is True and report['idiom_ownership_checked'] is True,'not a typed resource plan')
    routines=report['routines']
    require(0<len(routines)<=64,'routine count')
    operations=report['operations'];decisions=report['typed_decisions']
    for entry in operations+decisions:
        require(type(entry['routine']) is int and 0<=entry['routine']<len(routines),'unknown routine')
    # Unify nominal families at every observed argument/parameter boundary.
    # F and B in the trace encode transfer modes only.
    families={}
    parameters=[{} for _ in routines]
    for op in operations:
        if op['op']=='parameter':
            table=parameters[op['routine']]
            require(op['slot'] not in table,'duplicate parameter slot')
            table[op['slot']]=op['node']
    for d in decisions:
        key=(d['routine'],d['binding'])
        require(families.setdefault(key,d['type'])==d['type'],'inconsistent owner type')
    edges=[set() for _ in routines]
    for i,routine in enumerate(routines):
        ops=[op for op in operations if op['routine']==i]
        plan=deque(d for d in decisions if d['routine']==i)
        slots={};types={};loans=[];staged=None;publication=None
        def bind(decl,slot):
            require(decl>0 and decl not in slots and slot not in slots.values() and 0<=slot<routine['slots'],'invalid slot allocation')
            slots[decl]=slot
        def step(kind):
            d=plan.popleft() if plan else None
            require(d and d['op']==kind and d['site']>0,'missing or wrong decision for '+kind)
            decl=d['binding']
            require(d['type'] in ('FileResource','TcpListener','TcpResource'),'unknown owner type')
            require(types.setdefault(decl,d['type'])==d['type'],'inconsistent owner type')
            if kind!='acquire':require(decl in slots,'unbound owner')
            return d
        require(0<=routine['slots']<=64 and routine['parameters'].count('F')==routine['consumes'],'bad signature')
        signature=routine['parameters']
        require(set(signature)<=set('IFB'),'unknown mode')
        modes=signature.replace('I','')
        views={i for i,m in enumerate(modes) if m=='B'}
        require(len(modes)==sum(op['op']=='parameter' for op in ops),'bad parameter count')
        for op in ops:
            kind=op['op'];slot=op['slot'];site=op['node']
            require(-1<=slot<routine['slots'] and site>0,'bad slot or site')
            require(all(re.fullmatch('[a-f0-9]{16}',op[k]) for k in ('before','after')),'bad mask')
            before,after=[int(op[k],16) for k in ('before','after')]
            require((before|after)<1<<routine['slots'],'out-of-frame state')
            bit=0 if slot<0 else 1<<slot
            if staged:require(kind in ('consume','lend'),'uncommitted call')
            if publication:require(kind=='publish','unpublished result')
            if kind in ('acquire','parameter','publish'):
                require(bit and not before&bit and after==before|bit,'bad introduction')
                if kind=='parameter':bind(site,slot)
                else:
                    if kind=='acquire' and routine['slots'] and report['format']=='IDIOM-TCP-IR-1':
                        # Accept borrows the listener before introducing the client.
                        if plan and plan[0]['op']=='open':
                            listener=step('open')
                            require(listener['type']=='TcpListener' and before&(1<<slots[listener['binding']]),'bad accept')
                    d=step('acquire');bind(d['binding'],slot)
                    require(d['binding']==d['site'],'declaration identity mismatch')
                    if kind=='publish':
                        require(publication==(site,slot,op['callee']),'wrong call result')
                        publication=None
                    else:require(site==d['site'],'wrong acquisition site')
            elif kind=='precommit':
                target=op['callee'];require(0<=target<len(routines) and before==after,'bad call')
                edges[i].add(target)
                staged=(site,slot,target,before)
            elif kind in ('lend','consume'):
                require(staged==(site,slot,op['callee'],before),'missing precommit')
                target=routines[op['callee']]
                order=target['parameters'].replace('I','')
                require(('B' in order)==(kind=='lend'),'bad call mode')
                taken=seen=0
                for position,mode in enumerate(order):
                    arg=step('lend' if mode=='B' else 'consume')
                    param=parameters[op['callee']].get(position)
                    require(param is not None,'unknown argument position')
                    key=(op['callee'],param)
                    require(families.setdefault(key,arg['type'])==arg['type'],'argument family mismatch')
                    k=slots[arg['binding']]
                    owner=1<<k
                    require(before&owner and not seen&owner,'dead or duplicate argument')
                    seen|=owner
                    if mode=='F':
                        require(k not in views and all(x[1]!=k for x in loans),'invalid transfer')
                        taken|=owner
                require(after==before&~taken and target['result']==(slot>=0),'bad call transition')
                if target['result']:publication=(site,slot,op['callee'])
                staged=None
            elif kind=='loan-end':
                require(loans and loans.pop()[:2]==(site,slot) and before==after and before&bit,'unmatched loan')
            elif kind in ('read','send-byte','close','return','release','borrow','exclusive'):
                d=step({'read':'byte','release':'drop'}.get(kind,kind))
                require(slots[d['binding']]==slot and before&bit,'wrong binding or dead owner')
                if slot in views:require(kind in ('borrow','read'),'view escape or mutation')
                if kind in ('borrow','exclusive'):
                    require(site==d['site'] and (kind=='borrow' or all(x[1]!=slot for x in loans)),'conflicting loan')
                    loans.append((site,slot,kind))
                if kind=='send-byte':
                    require(d['type']=='TcpResource' and all(x[1]!=slot or x[2]=='exclusive' for x in loans),'shared write')
                if kind in ('close','release','return'):require(all(x[1]!=slot for x in loans),'loan escape')
                if kind=='release':require(site==d['binding'],'wrong drop')
                expected=0 if kind=='return' else before&~bit if kind in ('close','release') else before
                require(after==expected,'invalid local transition')
            elif kind=='finish':require(not after,'nonempty exit')
            else:require(kind in ('backedge','join') and slot==-1,'unknown operation')
        require(len(slots)==routine['slots'] and not loans and not staged and not publication and not plan,'incomplete plan')
    for k in range(len(routines)):
        for targets in edges:
            if k in targets:targets.update(edges[k])
    for routine,targets in zip(routines,edges):
        require(int(routine['reachable'],16)==sum(1<<k for k in targets),'call closure mismatch')
    return dict(routines=len(routines),operations=len(operations),decisions=len(decisions))

if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('usage: verify-r61-ir.py PLAN.json ...')
    for name in sys.argv[1:]:
        try:print(name,verify(json.loads(Path(name).read_text())))
        except (ValueError,KeyError,IndexError,TypeError) as err:raise SystemExit(f'{name}: {err}')
