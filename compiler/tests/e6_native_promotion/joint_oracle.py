#!/usr/bin/env python3
"""Independent whole-routine acquisition-state replay for emitted promotion fixtures.

The native compiler computes one vector per frame. This oracle replays a joint
vector using operation CFG edges, canonical binding provenance and generated
promotion receipts, then compares every concrete projection. It is developer
verification only and not a substitute for native admission.
"""
import argparse, collections, json, re
from pathlib import Path

def verify(report, cfile, require_promotion=True):
    j=json.loads(report.read_text()); g=j['operation_cfg']; c=cfile.read_text()
    slots={s['site']:s for e in g['resource_cleanup_edges'] for s in e['typed_acquisitions']}; assert slots
    order=sorted(slots); ix={s:i for i,s in enumerate(order)}
    bindings={v['binding']:v['acquisition_site'] for v in g['resource_binding_provenance']}
    parents={s:x.get('promotion_from',x.get('transfer_from')) for s,x in slots.items()}
    def physical(s):
        seen=set()
        while parents[s] is not None:
            assert s not in seen;seen.add(s);parent=parents[s];assert slots[parent]['nominal_type']==slots[s]['nominal_type'];s=parent
        return s
    roots={s:physical(s) for s in slots}
    promotions={}
    for m in re.finditer(r'idiom_issue_note_origin\(_idiom_issue_frame_mark, (\d+)\), \(idiom_promoted_(\d+) = idiom_custom_promote_planned\([^,]+, (\d+), (\d+)\)',c):
        orig,dest,source,receipt=map(int,m.groups());assert dest==receipt and slots[dest]['promotion_from']==source;assert orig not in promotions;promotions[orig]=(source,dest)
    assert len(promotions)==sum('promotion_from' in s for s in slots.values())
    ops={e['id']:e['resource_operation'] for e in j['expressions'] if 'resource_operation' in e}
    def edgekey(e):return e['from'],e['to'],e['kind'],e['issue']
    exit_edges=collections.defaultdict(dict)
    for e in g['resource_cleanup_edges']:
        key=edgekey(e);sc=e['scope'];ordered=tuple(s['site'] for s in e['typed_acquisitions']);assert sc not in exit_edges[key] or exit_edges[key][sc]==ordered;exit_edges[key][sc]=ordered
    expected=collections.defaultdict(set)
    for v in g['resource_cleanup_vectors']:expected[(v['scope'],*edgekey(v))].add(v['vector'])
    actual=collections.defaultdict(set);adj=collections.defaultdict(list);q=collections.deque();seen=set();zero=(1,)*len(order)
    for e in g['edges']:
        if e['from']<0 and e['to']>=0:q.append((e['routine'],e['to'],zero))
        elif e['from']>=0:adj[e['routine'],e['from']].append(e)
    commits=rollbacks=0
    while q:
        rid,node,prior=q.popleft();k=(rid,node,prior)
        if k in seen:continue
        seen.add(k);assert len(seen)<100000
        for e in adj[rid,node]:
            state=list(prior);success=not e['issue'];op=ops.get(node)
            def transfer(source,dest):
                assert state[ix[source]]==2 and state[ix[dest]]==1,(node,prior,source,dest)
                if success:state[ix[source]]=4;state[ix[dest]]=2
            if node in promotions:
                source,dest=promotions[node];transfer(source,dest)
                if success:commits+=1
                else:rollbacks+=1
            elif node in slots:
                s=slots[node]
                if 'promotion_from' in s:assert state[ix[node]]==2,(node,prior) # receipt reads a committed slot
                elif 'transfer_from' in s:transfer(s['transfer_from'],node)
                else:
                    assert state[ix[node]]==1
                    if success:state[ix[node]]=2
            elif op and op['kind']=='close':
                site=bindings[op['source_binding']];assert state[ix[site]]==2;state[ix[site]]=4
            elif op and op['kind'] in ('move','byte'):
                site=bindings[op['source_binding']];assert state[ix[site]]==2
            live=[roots[s] for s in order if state[ix[s]]==2];assert len(live)==len(set(live)),(node,state)
            key=edgekey(e)
            for sc,ordered in exit_edges.get(key,{}).items():
                if not ordered:continue
                vector=''.join(str(state[ix[s]]) for s in ordered);actual[(sc,*key)].add(vector)
                for s in ordered:state[ix[s]]=1
            if e['to']>=0:q.append((rid,e['to'],tuple(state)))
            else:assert not any(v==2 for v in state),(node,e,state)
    assert actual==expected,{'missing':{str(k):list(v-actual[k]) for k,v in expected.items() if v-actual[k]},'extra':{str(k):list(v-expected[k]) for k,v in actual.items() if v-expected[k]}}
    if require_promotion: assert commits and rollbacks
    return {'fixture':report.stem,'promotions':len(promotions),'joint_states':len(seen),'commit_edges':commits,'rollback_edges':rollbacks,'exit_vectors':sum(map(len,actual.values()))}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('test_output',type=Path);p.add_argument('result',type=Path);p.add_argument('--delayed-receipts',action='store_true');p.add_argument('--total-receipts',action='store_true');p.add_argument('--recovery-close',action='store_true');a=p.parse_args();rows=[]
    names=['managed','postcommit','multihop','roundtrip','two','moved']
    if a.delayed_receipts:names.extend(['gap-literals','gap-true-branch','gap-false-branch','gap-no-else','gap-combined'])
    if a.total_receipts:names.extend(['gap-comparison','gap-total-branch','gap-nested','gap-not'])
    if a.recovery_close:names=['handler-close','managed-handler-close','protected-close-raise','both-paths-close','conditional-close-live-join']
    for name in names:
        row=verify(a.test_output/(name+'.json'),a.test_output/(name+'.c'),not a.recovery_close);rows.append(row);print(row)
    a.result.write_text(json.dumps(rows,indent=2)+'\n')
