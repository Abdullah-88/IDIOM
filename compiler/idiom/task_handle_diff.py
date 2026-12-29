"""Independent set-lattice replay of native checked task-handle reports.

Uses reported scope membership and join-site classification, cross-checks
canonical binding/operand/TaskFailure identities, then computes reachable
statement states. Not a parser or independent admission engine; the source
checker and native operation CFG are authoritative for source semantics.
"""
from collections import defaultdict,deque
import argparse,json
from pathlib import Path
from .semantic_audit import audit,need

ABSENT,LIVE,CONSUMED=1,2,4

def compare(report):
    audit(report)
    need(report['operation_cfg']['ordinary_gate'],'ordinary ownership gate not active')
    bindings={b['id']:b for b in report['bindings']}
    blocks={b['id']:b for b in report['blocks']}
    expr={e['id']:e for e in report['expressions']}
    sites={s['id']:s for s in report['sites']}
    handles={h['id']:h for h in report['handle_flows']}
    need(set(handles)=={i for i,b in bindings.items() if b['type']=='task handle'},'incomplete task binding inventory')
    parents=defaultdict(list)
    for e in expr.values():
        for child in e['children']:parents[child].append(e)
    edges=defaultdict(list)
    for e in report['edges']:edges[e['routine'],e['from']].append(e)
    result=[];checks=0;exceptions=0
    for bid,h in handles.items():
        b=bindings[bid];rid=h['routine'];need(b['routine']==rid and b['scope']==h['scope'] and blocks[bid]['kind']=='Create','handle declaration identity')
        masks={s['block']:s['before_mask'] for s in h['states']};scope=set(masks)
        joins=set(h['joins']);need(len(joins)==len(h['joins']) and h['join'] in joins and joins<=scope and bid in scope,'join/scope inventory')
        starts=[s for s in sites.values() if s['block']==bid and s['worker']>=0 and s['issue']=='TaskFailure' and expr[s['id']]['kind']=='Call' and expr[s['id']]['type']=='task handle']
        need(len(starts)==1,'missing checked spawn site')
        operations={}
        for e in expr.values():
            if e['binding']!=bid:continue
            need(e['kind']=='Name' and e['block'] in scope and len(parents[e['id']])==1,'escaped task handle')
            parent=parents[e['id']][0];s=sites.get(parent['id']);stmt=e['block']
            need(parent['kind']=='Length' and parent['children']==[e['id']] and s is not None and s['block']==stmt and s['worker']==-1 and s['callee']==-1 and s['issue']=='TaskFailure','non-task handle operation')
            need(stmt not in operations,'multiple operations in statement')
            operations[stmt]='join' if stmt in joins else 'cancel'
        need(joins<=set(operations),'join lacks canonical handle operand')
        state=defaultdict(set);state[-3]={ABSENT};pending=deque([-3]);queued={-3}
        def transfer(e,prior,verify=False):
            src,dst=e['from'],e['to'];out=set(prior)
            if src not in scope:return {ABSENT}
            if src==bid:
                if verify:need(prior=={ABSENT},'acquisition requires absent state')
                out={LIVE}
            if src in operations:
                if verify:need(prior=={LIVE},'task operation requires definitely live handle')
                if operations[src]=='join':out={CONSUMED}
            if e['issue']:out|=prior
            if dst not in scope:
                if verify and not e['issue']:need(LIVE not in out,'live handle escapes normal scope exit')
                out={ABSENT}
            return out
        while pending:
            src=pending.popleft();queued.remove(src)
            for e in edges[rid,src]:
                dst=e['to'];out=transfer(e,state[src]);
                if dst>=0 and not out<=state[dst]:
                    state[dst]|=out
                    if dst not in queued:queued.add(dst);pending.append(dst)
        for (r,src),es in edges.items():
            if r!=rid or not state[src]:continue
            for e in es:
                transfer(e,state[src],True)
                if src in scope and e['issue']:exceptions+=1
        for node,mask in masks.items():
            observed=sum(state[node]);need(mask==observed,f'handle state mismatch at {bid}:{node}, native={mask}, replay={observed}');checks+=1
        result.append({'binding':bid,'states':len(masks),'joins':len(joins),'cancels':len(operations)-len(joins)})
    return {'handles':len(handles),'state_comparisons':checks,'exception_edge_checks':exceptions,'per_handle':result}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report',type=Path);a=p.parse_args()
    print(json.dumps(compare(json.loads(a.report.read_text())),sort_keys=True))
if __name__=='__main__':main()
