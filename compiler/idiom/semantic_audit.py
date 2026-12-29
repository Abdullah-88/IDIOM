"""Independent integrity checks for the native E6 semantic report (not an admission gate)."""
from __future__ import annotations
import argparse, collections, json, sys
from pathlib import Path

class AuditError(ValueError): pass

def need(ok, message):
    if not ok: raise AuditError(message)

def index(rows, key, label):
    out={}
    for row in rows:
        v=row[key]
        need(type(v) is int and v >= 0 and v not in out, f'{label}: invalid/duplicate {key} {v}')
        out[v]=row
    return out

def audit(x):
    need(x['format']=='IDIOM-E6A-SEMANTIC-1' and x['expression_ir_version']==1, 'unsupported report format')
    routines=index(x['routines'],'id','routine'); blocks=index(x['blocks'],'id','block')
    expr=index(x['expressions'],'id','expression'); bindings=index(x['bindings'],'id','binding')
    need(not blocks.keys() & expr.keys(), 'block/expression identity collision')
    nodes={**blocks,**expr}
    for a in [*blocks.values(),*bindings.values(),*expr.values()]:
        need(a['routine'] in routines, 'unknown routine')
    # Extended native reports may carry canonical field mutation targets.
    # Historical reports omit these fields and remain readable.
    for b in blocks.values():
        if 'binding_id' in b or 'field' in b:
            need(b['kind']=='SetField' and type(b.get('binding_id')) is int and isinstance(b.get('field'),str) and bool(b['field']), 'invalid mutation target metadata')
            v=bindings.get(b['binding_id'])
            need(v is not None and v['routine']==b['routine'] and v['name']==b['binding'], 'mutation binding identity/name mismatch')
            types=[t for t in x['types'] if t['name']==v['type']]
            need(len(types)==1 and any(f['name']==b['field'] for f in types[0]['properties']), 'mutation field not present on owner type')
    for e in expr.values():
        b=blocks.get(e['block']); need(b is not None and b['routine']==e['routine'], 'expression block ownership')
        need(bool(e['type']) and bool(e['lowered_type']), 'missing expression type')
        for c in e['children']:
            need(c in expr and c>e['id'] and expr[c]['block']==e['block'] and expr[c]['routine']==e['routine'], 'invalid ordered operand reference')
        if e['kind'] in ('Name','Move'):
            v=bindings.get(e['binding']); need(v is not None and v['routine']==e['routine'] and v['type']==e['type'], 'binding identity/type mismatch')
    def check_edges(edges, inventory):
        for e in edges:
            r=e['routine']; need(r in routines,'edge routine')
            for k,negative in [('from',{-3}),('to',{-1,-2})]:
                n=e[k]; need(n in negative or n in inventory and inventory[n]['routine']==r, 'edge endpoint/routine mismatch')
            need(bool(e['issue'])==(e['kind'] in ('exception','exception-call')), 'edge issue classification')
    check_edges(x['edges'],blocks)
    op=x['operation_cfg']; need(op['version']==1 and type(op['ordinary_gate']) is bool,'operation CFG schema')
    snapshots=index(op.get('snapshot_entries',[]),'id','snapshot')
    need(not snapshots.keys() & nodes.keys(),'snapshot vertex collision')
    need(not snapshots or op['ordinary_gate'],'snapshot without authoritative gate')
    loop_snapshots={}
    for snap in snapshots.values():
        loop=blocks.get(snap['block']); owner=bindings.get(snap['binding'])
        need(loop is not None and loop['kind']=='For' and loop['routine']==snap['routine'],'invalid snapshot loop')
        need(owner is not None and owner['routine']==snap['routine'] and owner['name']==snap['collection'],'snapshot source identity')
        need(loop['id'] not in loop_snapshots,'duplicate snapshot per loop')
        loop_snapshots[loop['id']]=snap
    if 'snapshot_entries' in op:
        need(set(loop_snapshots)=={i for i,b in blocks.items() if b['kind']=='For'},'missing iterator snapshot')
    nodes.update(snapshots)
    if 'ownership_access_states' in op:
        need(op['ordinary_gate'] and isinstance(op['ownership_access_states'],list), 'access states without ordinary gate')
        seen=set()
        for a in op['ownership_access_states']:
            b=bindings.get(a['binding']);n=nodes.get(a['site']);key=(a['binding'],a['site'])
            need(b is not None and n is not None and b['routine']==n['routine'] and key not in seen, 'access state identity/duplicate')
            need(a['kind'] in ('read','move','initialize','reset','mutate','borrow-shared','borrow-exclusive') and type(a['before_mask']) is int and 1<=a['before_mask']<=7, 'invalid access state kind/mask')
            seen.add(key)
    entries=index(op['statement_entries'],'block','statement entry')
    need(entries.keys()==blocks.keys(),'statement entry coverage')
    for b,a in entries.items():
        n=a['entry']; need(n==b or n in expr and expr[n]['block']==b or n in snapshots and snapshots[n]['block']==b,'statement entry ownership')
    check_edges(op['edges'],nodes)
    key=lambda e:(e['routine'],e['from'],e['to'],e['kind'],e['issue'])
    iterator_scopes={f['binding']:{v['block'] for v in f['states']} for f in x['value_flows'] if bindings[f['binding']]['role']=='iterator'}
    def normal_entry(e):
        dst=e['to']; src=e['from']
        if dst in loop_snapshots and (src==dst or src in iterator_scopes.get(dst,set())): return dst
        return entries[dst]['entry'] if dst>=0 else dst
    expected=collections.Counter((e['routine'],e['from'],normal_entry(e),e['kind'],'') for e in x['edges'] if not e['issue'])
    expected_snapshots=collections.Counter((v['routine'],v['id'],v['block'],'snapshot','') for v in snapshots.values())
    need(expected_snapshots==collections.Counter(key(e) for e in op['edges'] if e['kind']=='snapshot'),'snapshot edge mismatch')

    actual=collections.Counter(key(e) for e in op['edges'] if not e['issue'] and (e['from'] in blocks or e['from']==-3))
    need(expected==actual,'normal statement-to-operation edge correspondence')
    sites=index(x['sites'],'id','effect site')
    for s in sites.values():
        need(s['block'] in blocks and blocks[s['block']]['routine']==s['routine'],'effect site block ownership')
        need(s['id'] in nodes and nodes[s['id']]['routine']==s['routine'],'effect site identity')
        need(all(s[k]==-1 or s[k] in routines for k in ('callee','worker')),'effect site target')
    expected=collections.Counter()
    for s in sites.values():
        if s['issue']: expected[(s['routine'],s['id'],'exception',s['issue'])]+=1
        if s['callee']>=0:
            for issue in routines[s['callee']]['escaping_issues']: expected[(s['routine'],s['id'],'exception-call',issue)]+=1
    actual=collections.Counter((e['routine'],e['from'],e['kind'],e['issue']) for e in op['edges'] if e['issue'])
    need(expected==actual,'exception operation site correspondence')
    for event in x['ownership_events']:
        need(event['binding'] in bindings and event['block'] in blocks and bindings[event['binding']]['routine']==blocks[event['block']]['routine'],'ownership event closure')
    flows=index(x['value_flows'],'binding','value flow')
    for b,f in flows.items():
        need(b in bindings and bindings[b]['type']!='task handle','value flow binding')
        for n,s in index(f['states'],'block','value state').items():
            need(n in blocks and blocks[n]['routine']==bindings[b]['routine'] and type(s['before_mask']) is int and 0<=s['before_mask']<=7,'value state mask/ownership')
    for h in x['handle_flows']:
        need(h['routine'] in routines and h['id'] in blocks and blocks[h['id']]['routine']==h['routine'],'handle identity')
        states=index(h['states'],'block','handle state')
        for n,s in states.items():
            need(n in blocks and blocks[n]['routine']==h['routine'] and type(s['before_mask']) is int and 0<=s['before_mask']<=7,'handle state mask/ownership')
        need(all(j in states for j in h['joins']),'handle join closure')
    for l in x['lexical_loans']:
        need(l['binding'] in bindings,'loan binding'); active=set(l['active_blocks'])
        need(all(b in blocks and blocks[b]['routine']==bindings[l['binding']]['routine'] for b in active),'loan block ownership')
        for i in l['exit_edges']:
            need(type(i) is int and 0<=i<len(x['edges']),'loan exit index'); e=x['edges'][i]
            need(e['from'] in active and e['to'] not in active,'loan exit boundary')
    unlinked=op['unlinked_expressions']; need(all(i in expr for i in unlinked),'unknown unlinked expression')
    need(not op['ordinary_gate'] or not unlinked,'ordinary gate with unlinked expressions')
    return {'routines':len(routines),'blocks':len(blocks),'expressions':len(expr),'operation_edges':len(op['edges']),'ordinary_gate':op['ordinary_gate'],'unlinked_expressions':len(unlinked)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report',type=Path);a=p.parse_args()
    try: print(json.dumps(audit(json.loads(a.report.read_text())),sort_keys=True));return 0
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e: print('audit failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
