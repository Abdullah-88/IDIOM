#!/usr/bin/env python3
"""Check linear connection lifetimes and graph exclusion evidence."""
import json,re,runpy,sys
from pathlib import Path
legacy=runpy.run_path(str(Path(__file__).with_name('verify-r61-ir.py')))['verify']

def require(ok,reason):
    if not ok:raise ValueError(reason)

def verify(report):
    tasks=report['connect_tasks']
    nodes=report['graph_nodes']
    require(type(tasks) is list and type(nodes) is list,'invalid tables')
    require(len(tasks)<=32 and len(nodes)<=64 and not (nodes and tasks),'table limits')
    require(type(report['task_failure_handler']) is bool,'invalid recovery')
    require(nodes or not report['task_failure_handler'],'handler outside graph')
    names=set()
    sites=set()
    for task in tasks:
        name=task['name']
        require(re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,62}',name) and name not in names,'duplicate or invalid task')
        names.add(name)
        start,end=task['start'],task['end']
        require(type(start) is int and type(end) is int and 0<start<end,'invalid lifetime')
        require(not sites.intersection([start,end]),'overlapping operation sites')
        sites.update([start,end])
        require(task['operation'] in ('await','cancel'),'invalid terminal operation')
    if not nodes:
        if tasks:require(report['format']=='IDIOM-TCP-IR-1','non-TCP connection task')
        return legacy(report)
    require(report['format']=='IDIOM-TASK-SCOPE-1' and report['executable_admission'] is True,'invalid graph')
    ops=[o for o in report['operations'] if o['op']=='graph-node']
    require(len(ops)==len(nodes),'missing graph operations')
    locks={}
    edges=[]
    for i,node in enumerate(nodes):
        name=node['name']
        require(re.fullmatch('[A-Za-z][A-Za-z0-9_]*',name) and name not in names,'duplicate or invalid node')
        names.add(name)
        require(ops[i]['slot']==i and 0<=ops[i]['callee']<len(report['routines']),'invalid worker')
        require(type(node['line']) is int and node['line']>0 and node['line'] not in sites,'bad node location')
        sites.add(node['line'])
        mask=node['dependencies']
        require(re.fullmatch('[0-9a-f]{16}',mask),'invalid edge mask')
        deps=int(mask,16)
        require(deps<1<<len(nodes),'unknown dependency')
        edges.append(deps)
        lock=node['lock']
        if lock:
            require(re.fullmatch('[A-Za-z][A-Za-z0-9_]*',lock),'invalid lock')
            prior=locks.get(lock,0)
            require(deps&prior==prior,'missing lock ordering')
            locks[lock]=prior|(1<<i)
    remaining=set(range(len(nodes)))
    while remaining:
        blocked=sum(1<<n for n in remaining)
        ready={n for n in remaining if edges[n]&blocked==0}
        require(ready,'dependency cycle')
        remaining-=ready
    return dict(nodes=len(nodes),locks=len(locks))

if __name__=='__main__':
    if len(sys.argv)<2:raise SystemExit('provide semantic JSON files')
    for arg in sys.argv[1:]:
        print(arg,verify(json.loads(Path(arg).read_text())))
