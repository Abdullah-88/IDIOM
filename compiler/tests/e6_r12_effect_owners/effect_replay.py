#!/usr/bin/env python3
"""Independent effect-set replay over the native statement CFG.

Checks fixed-point least solution from direct escaping sites and call edges.
Handler routing is supplied by the compiler graph, not independently parsed.
"""
from collections import defaultdict

def replay(graph):
    routines={r['id']:r for r in graph['routines']}
    blocks={b['id']:b['routine'] for b in graph['blocks']}
    exits=defaultdict(set)
    for e in graph['edges']:
        if e['kind'] in ('exception','exception-call'):
            assert e['routine']==blocks[e['from']] and e['issue']
            assert e['to']==-2 or blocks[e['to']]==e['routine']
            exits[e['routine'],e['from'],e['kind'],e['issue']].add(e['to'])
    assert all(len(v)==1 for v in exits.values()), exits
    inferred={rid:set() for rid in routines}
    direct=set(); calls=[]
    for site in graph['sites']:
        rid,block,issue,callee=site['routine'],site['block'],site['issue'],site['callee']
        assert blocks[block]==rid
        if issue:
            key=(rid,block,'exception',issue); assert key in exits
            direct.add(key)
            if -2 in exits[key]: inferred[rid].add(issue)
        if callee>=0:
            assert callee in routines; calls.append((rid,block,callee))
    changed=True; iterations=0; used=set(direct)
    while changed:
        changed=False; iterations+=1
        for rid,block,callee in calls:
            for issue in tuple(inferred[callee]):
                key=(rid,block,'exception-call',issue);assert key in exits,key
                used.add(key)
                if -2 in exits[key] and issue not in inferred[rid]:
                    inferred[rid].add(issue);changed=True
        assert iterations<=len(routines)+2
    assert used==set(exits), (used,set(exits))
    assert inferred=={rid:set(r['escaping_issues']) for rid,r in routines.items()}
    return {'routines':len(routines),'pairs':sum(map(len,inferred.values())),'iterations':iterations,'calls':len(calls)}
