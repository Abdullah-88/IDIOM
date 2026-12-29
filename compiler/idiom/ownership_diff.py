"""Independent worklist replay of the native statement-level may-ownership report.
Scope membership and event inventory are report inputs, not independently parsed.
This is not the operation-level admission gate or a proof of source ownership.
"""
from __future__ import annotations
import argparse, collections, json, sys
from pathlib import Path
from .semantic_audit import audit, need

ABSENT, LIVE, MOVED = 1, 2, 4

def solve(blocks, edges, inside, role, binding, events):
    """Monotone union of sets of concrete alternatives; no native pass order."""
    outgoing=collections.defaultdict(list)
    for e in edges: outgoing[e['from']].append(e)
    actions=collections.defaultdict(set)
    for ev in events: actions[ev['block']].add(ev['kind'])
    states={b:set() for b in blocks}; states[-3]={ABSENT}
    todo=collections.deque([-3]); queued={-3}
    while todo:
        orig=todo.popleft();queued.remove(orig)
        prior=states[orig]
        for e in outgoing[orig]:
            dst=e['to']
            if dst<0: continue
            if orig not in inside:
                result={LIVE if role in ('parameter','iterator') else ABSENT}
            else:
                result=set(prior); act=actions[orig]
                if 'move' in act:result={MOVED}
                elif 'conditional-move' in act:result.add(MOVED)
                if e['issue']:result.update(prior)
                elif 'reset' in act or orig==binding and role=='local':result={LIVE}
            if dst not in inside:result={ABSENT}
            if not result<=states[dst]:
                states[dst].update(result)
                if dst not in queued:todo.append(dst);queued.add(dst)
    return {b:sum(states[b]) for b in inside}

def compare(report):
    audit(report)
    bindings={b['id']:b for b in report['bindings']}
    flows={f['binding']:f for f in report['value_flows']}
    need(flows.keys()=={b for b,v in bindings.items() if v['type']!='task handle'},'incomplete value flow inventory')
    need(len(bindings)*len(report['blocks'])<=65536,'binding/block budget')
    need(all(e['kind'] in ('move','conditional-move','reset') for e in report['ownership_events']),'unknown ownership event')
    differences=[];count=0
    for bid,flow in flows.items():
        b=bindings[bid];rid=b['routine'];role=b['role']
        need(role in ('local','parameter','iterator'),'unknown binding role')
        blocks={s['id'] for s in report['blocks'] if s['routine']==rid}
        expected={s['block']:s['before_mask'] for s in flow['states']}
        events=[e for e in report['ownership_events'] if e['binding']==bid]
        actual=solve(blocks,[e for e in report['edges'] if e['routine']==rid],set(expected),role,bid,events)
        for n,v in expected.items():
            count+=1
            if actual[n]!=v:differences.append({'binding':bid,'block':n,'native':v,'independent':actual[n]})
    return {'bindings':len(flows),'states':count,'differences':differences,'matched':not differences}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report',type=Path);a=p.parse_args()
    try:r=compare(json.loads(a.report.read_text()));print(json.dumps(r,sort_keys=True));return 0 if r['matched'] else 1
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e:print('ownership replay failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
