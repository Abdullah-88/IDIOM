"""Independent operation-level replay of accepted native ownership reports.

The checker uses concrete state alternatives, not native bitmask propagation.
Lexical membership, CFG edges and expression binding IDs are reported inputs.
Older reports omit SetField owner identity and remain explicitly partial.
New reports provide a canonical owner ID, cross-checked against independent
lexical resolution. No compiler fallback.
"""
from __future__ import annotations
import argparse, collections, json, sys
from pathlib import Path
from .semantic_audit import audit, need
from .e6b_completion_screen import validate_graph

ABSENT, LIVE, MOVED = 1, 2, 4
MUTATIONS = {'Append', 'SetIndex', 'AppendText', 'ClearBuffer', 'SetField'}
LIVE_ACCESS = {'read','move','mutate','borrow-shared','borrow-exclusive'}

def compare(report):
    audit(report)
    graph=report['operation_cfg']
    need(graph['ordinary_gate'], 'native ordinary gate not active')
    validate_graph(report)
    blocks={x['id']:x for x in report['blocks']}
    exprs={x['id']:x for x in report['expressions']}
    bindings={x['id']:x for x in report['bindings']}
    flows={x['binding']:x for x in report['value_flows']}
    # Checked task handles have a separate affine statement-lattice report.
    # Their lowered storage still participates in the ordinary operation gate;
    # use the separately reported lexical membership for access replay.
    handles={x['id']:x for x in report['handle_flows']}
    need(not flows.keys() & handles.keys() and flows.keys() | handles.keys()==bindings.keys(), 'ordinary/handle binding inventory incomplete')
    need(set(handles)=={i for i,b in bindings.items() if b['type']=='task handle'}, 'handle binding inventory mismatch')
    need(all(b['role'] in ('local','parameter','iterator') for b in bindings.values()),'unsupported binding role')
    by_routine=collections.Counter(b['routine'] for b in bindings.values())
    need(len(bindings)<=1024 and all(n<=64 for n in by_routine.values()) and len(graph['edges'])<=16384, 'native gate budget')
    scope={i:{s['block'] for s in f['states']} for i,f in (flows|handles).items()}
    snapshots={x['id']:x for x in graph.get('snapshot_entries',[])}
    vertices=blocks|exprs|snapshots
    vertex_counts=collections.Counter(v['routine'] for v in vertices.values())
    need(sum(n*max(1,by_routine[r]) for r,n in vertex_counts.items())<=524288,'replay budget')
    def block_of(site): return vertices[site].get('block',site) if site in vertices else site
    def resolve(site,name):
        rid=blocks[site]['routine']
        ids=[i for i,b in bindings.items() if b['routine']==rid and b['name']==name and site in scope[i] and (b['role']=='parameter' or i<site)]
        need(bool(ids), f'unresolved statement binding {site}:{name}')
        # Concrete generic rendering may place the parameter array after the
        # routine body; lexical locals nevertheless shadow formal parameters.
        return max(ids,key=lambda i:(bindings[i]['role']!='parameter',i))
    events=collections.defaultdict(dict)
    def add(binding,site,kind):
        need(binding in bindings and site in vertices and site not in events[binding], 'ambiguous access inventory')
        need(bindings[binding]['routine']==vertices[site]['routine'] and block_of(site) in scope[binding], 'access outside reported scope')
        events[binding][site]=kind
    for i,e in exprs.items():
        if e['kind'] in ('Name','Move'):
            add(e['binding'],i,'read' if e['kind']=='Name' else 'move')
    for i,snapshot in snapshots.items():
        b=resolve(snapshot['block'],snapshot['collection'])
        need(b==snapshot['binding'],'snapshot source lexical resolution disagreement')
        add(b,i,'read')
    loans={l['id']:l for l in report['lexical_loans']}
    missing=[]
    for i,b in blocks.items():
        k=b['kind']
        if k=='Create':
            need(i in bindings,'missing local declaration');add(i,i,'initialize')
        elif k=='SetVar':add(resolve(i,b['binding']),i,'reset')
        elif k=='SetField':
            # Legacy reports lack canonical identity. Do not silently infer
            # completeness from a name-only record or RHS operands.
            if 'binding_id' not in b:
                missing.append(i)
                if b['binding']:add(resolve(i,b['binding']),i,'mutate')
            else:
                target=resolve(i,b['binding'])
                need(target==b['binding_id'],'field mutation lexical binding disagreement')
                add(target,i,'mutate')
        elif k in MUTATIONS:add(resolve(i,b['binding']),i,'mutate')
        elif k=='Borrow':
            need(i in loans,'missing loan inventory')
            l=loans[i];need(resolve(i,b['binding'])==l['binding'],'loan binding disagreement')
            add(l['binding'],i,'borrow-exclusive' if l['exclusive'] else 'borrow-shared')
    # Cross-check statement reset inventory independently resolved above.
    expected={(i,s) for i,ev in events.items() for s,k in ev.items() if k=='reset'}
    actual={(e['binding'],e['block']) for e in report['ownership_events'] if e['kind']=='reset'}
    need(expected==actual,'reset inventory disagreement')
    outgoing=collections.defaultdict(list)
    for e in graph['edges']:outgoing[(e['routine'],e['from'])].append(e)
    violations=[];checks=0;states_count=0;state_rows=[]
    for bid,b in bindings.items():
        rid=b['routine']; inside=lambda n:n>=0 and block_of(n) in scope[bid]
        state=collections.defaultdict(set);state[-3]={ABSENT}
        pending=collections.deque([-3]); queued={-3}; ev=events[bid]
        while pending:
            origin=pending.popleft();queued.remove(origin)
            for edge in outgoing[rid,origin]:
                target=edge['to']
                if target<0:continue
                result=set(state[origin])
                if not inside(origin):result={LIVE if b['role']=='parameter' or b['role']=='iterator' and origin==bid and edge['kind']=='body' else ABSENT}
                elif not edge['issue']:
                    action=ev.get(origin)
                    if action=='move':result={MOVED}
                    elif action in ('reset','initialize'):result={LIVE}
                if not inside(target):result={ABSENT}
                if not result<=state[target]:
                    state[target].update(result)
                    if target not in queued:queued.add(target);pending.append(target)
        states_count+=sum(bool(v) for n,v in state.items() if n>=0)
        for site,k in sorted(ev.items()):
            before=state[site]
            if not before:continue
            checks+=1;state_rows.append({'binding':bid,'site':site,'kind':k,'before_mask':sum(before)})
            if k in LIVE_ACCESS and before!={LIVE} or k=='reset' and ABSENT in before:
                violations.append({'binding':bid,'site':site,'kind':k,'states':sorted(before),'reason':'not-definitely-live'})
            for l in loans.values():
                if l['binding']!=bid or l['id']==site or block_of(site) not in l['active_blocks']:continue
                if k in ('move','borrow-exclusive') or k=='borrow-shared' and l['exclusive'] or k in ('reset','mutate') and not l['exclusive']:
                    violations.append({'binding':bid,'site':site,'kind':k,'reason':'lexical-loan-conflict','loan':l['id']})
    # Native access masks are optional in historical reports. In the new report
    # they are generated by the same gate computation used for admission.
    native=graph.get('ownership_access_states')
    compared=0;differences=[]
    if native is not None:
        key=lambda a:(a['binding'],a['site'],a['kind'])
        expect={key(a):a['before_mask'] for a in native}
        observed={key(a):a['before_mask'] for a in state_rows}
        for k in sorted(expect.keys()|observed.keys()):
            compared+=1
            if expect.get(k)!=observed.get(k):
                differences.append({'binding':k[0],'site':k[1],'kind':k[2],'native':expect.get(k),'replayed':observed.get(k),'reason':'native-access-state-disagreement'})
        violations.extend(differences)
    return {'complete':not missing,'matched_native_acceptance':not violations and not missing,'bindings':len(bindings),'states':states_count,'reachable_accesses':checks,'unresolved_field_mutations':missing,'violations':violations,'access_states':state_rows,'native_states_available':native is not None,'native_states_matched':native is not None and not differences,'state_comparisons':compared,'state_differences':differences}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report',type=Path);p.add_argument('--require-native-states',action='store_true',help='return incomplete status for legacy reports without native masks');a=p.parse_args()
    try:
        r=compare(json.loads(a.report.read_text()));print(json.dumps(r,sort_keys=True));return 1 if r['violations'] else (0 if r['complete'] and (r['native_states_matched'] or not a.require_native_states) else 3)
    except (OSError,ValueError,KeyError,TypeError,IndexError,AssertionError,RecursionError) as e:
        print('operation replay failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
