"""Independent finite-set replay extended for explicit named reborrows.
Uses reported expression structure, canonical paths, declaration scopes and CFG;
not a raw-source parser or proof of extraction completeness.
"""
from collections import defaultdict, deque

def covers(a,b): return b[:len(a)]==a

def replay(j):
    g=j['operation_cfg']; assert g['ordinary_gate'] and not g['unlinked_expressions']
    exprs={x['id']:x for x in j['expressions']}; blocks={x['id']:x for x in j['blocks']}; bindings={x['id']:x for x in j['bindings']}
    parents={c:x['id'] for x in exprs.values() for c in x['children']}
    scope={f['binding']:{s['block'] for s in f['states']} for f in j['value_flows']}
    events=defaultdict(dict)
    def add(b,s,k,p=()):
        assert b in bindings and s not in events[b],(b,s,k,p)
        events[b][s]=(k,p)
    def field(x):
        op=x['ownership_path'];cur=x;depth=0
        while cur['kind']=='Field':
            depth+=1;cur=exprs[cur['children'][0]]
        assert cur['kind']=='Name' and cur['binding']==op['binding'] and depth==len(op['fields'])
        return op['binding'],tuple(op['fields'])
    for x in exprs.values():
        i=x['id'];kind=x['kind']; projection=parents.get(i) in exprs and exprs[parents[i]]['kind']=='Field'
        if kind=='Name' and not projection:add(x['binding'],i,'read')
        if kind=='Field' and not projection and x.get('ownership_path'):
            bid,p=field(x);add(bid,i,'field-read',p)
        if kind=='Move':
            child=exprs[x['children'][0]]
            if child['kind']=='Field':
                bid,p=field(child);assert bid==x['binding'];add(bid,i,'field-move',p)
            else:add(x['binding'],i,'move')
    for b in blocks.values():
        i=b['id'];kind=b['kind']
        if kind=='Create':add(i,i,'initialize')
        if kind=='SetField':add(b['binding_id'],i,'mutate',(b['field'],))
        if kind=='SetVar':
            candidates=[x['binding'] for x in j['ownership_events'] if x['block']==i and x['kind']=='reset']
            assert len(candidates)==1,(b,candidates);add(candidates[0],i,'reset')
    loans={l['id']:l for l in j['lexical_loans']}; named={l['alias']:l for l in loans.values() if 'alias' in l}
    assert len(named)==sum('alias' in l for l in loans.values())
    def loan_path(l):return tuple(filter(None,l.get('path_key','').split('/')))
    for l in named.values():
        parent=l.get('reborrow_of')
        if parent:
            p=named[parent];assert (p['exclusive'] or not l['exclusive']) and p['binding']==l['binding'] and covers(loan_path(p),loan_path(l))
            assert l['id'] in p['active_blocks'] and set(l['active_blocks'])<=set(p['active_blocks'])
        else:
            for p in named.values():
                if p['id'] != l['id'] and l['id'] in p['active_blocks']:
                    if p['binding']==l['binding']:
                        assert not covers(loan_path(p),loan_path(l)) and not covers(loan_path(l),loan_path(p)),(p,l)
    def explicit_ancestor(child,ancestor):
        if child not in loans:return False
        seen=set();p=loans[child].get('reborrow_of')
        while p:
            assert p not in seen;seen.add(p);l=named[p]
            if l['id']==ancestor:return True
            p=l.get('reborrow_of')
        return False
    for loan in j['lexical_loans']:
        p=loan_path(loan)
        add(loan['binding'],loan['id'],'borrow-exclusive' if loan['exclusive'] else 'borrow-shared',p)
    outgoing=defaultdict(list)
    for e in g['edges']:outgoing[e['routine'],e['from']].append(e)
    def stmt(i):return exprs[i]['block'] if i in exprs else i
    expected_root={};expected_field={};join_restores=0; moved_restores=0
    for bid,b in bindings.items():
        ev=events[bid];paths={()}|{p for k,p in ev.values()};rid=b['routine'];inside=lambda i:i>=0 and stmt(i) in scope[bid]
        for path in paths:
            states=defaultdict(set);states[-3]={1};work=deque([-3]);queued={-3}
            while work:
                u=work.popleft();queued.remove(u)
                for e in outgoing[rid,u]:
                    v=e['to']
                    if v<0:continue
                    result=set(states[u])
                    if not inside(u):result={2 if b['role']=='parameter' else 1}
                    elif not e['issue'] and u in ev:
                        k,p=ev[u]
                        if k=='move' or (k=='field-move' and path and covers(p,path)):result={4}
                        elif k in ('initialize','reset') or (k=='mutate' and p and path and covers(p,path)):result={2}
                    if not inside(v):result={1}
                    if not result<=states[v]:
                        states[v].update(result)
                        if v not in queued:queued.add(v);work.append(v)
            for site,(k,p) in ev.items():
                st=states[site]
                if not st:continue
                # All tracked descendant paths must be live for consuming ancestors.
                if path and covers(p,path) and k in ('read','field-read','move','field-move','borrow-shared','borrow-exclusive'):
                    assert st=={2},(bid,site,path,st,k)
                selected=(p==path) if path else k!='field-read'
                if not selected:continue
                if k in ('read','field-read','move','field-move','borrow-shared','borrow-exclusive','mutate'):
                    if k=='mutate' and path:assert st<= {2,4},(bid,site,path,st)
                    else:assert st=={2},(bid,site,path,st)
                if k=='reset':assert 1 not in st
                if path:
                    expected_field[bid,site,k,'/'+ '/'.join(path)]=sum(st)
                    if k=='mutate' and st=={4}:moved_restores+=1
                    if k=='mutate' and st=={2,4}:join_restores+=1
                else:expected_root[bid,site,k]=sum(st)
                for l in j['lexical_loans']:
                    if l['binding']!=bid or l['id']==site or stmt(site) not in l['active_blocks']:continue
                    lp=tuple(filter(None,l.get('path_key','').split('/')))
                    if not (covers(lp,p) or covers(p,lp)):continue
                    conflict=k in ('move','field-move','borrow-exclusive') or k=='borrow-shared' and l['exclusive'] or k in ('reset','mutate') and not l['exclusive']
                    permitted=k in ('borrow-exclusive','borrow-shared') and l['exclusive'] and covers(loan_path(l),p) and explicit_ancestor(site,l['id'])
                    assert not conflict or permitted,(bid,site,k,l)
    actual_root={(r['binding'],r['site'],r['kind']):r['before_mask'] for r in g['ownership_access_states']}
    actual_field={(r['binding'],r['site'],r['kind'],r['path_key']):r['before_mask'] for r in g['field_access_states']}
    assert len(actual_root)==len(g['ownership_access_states']) and len(actual_field)==len(g['field_access_states'])
    assert actual_root==expected_root,('root',expected_root,actual_root)
    assert actual_field==expected_field,('field',expected_field,actual_field)
    return dict(root_states=len(actual_root),field_states=len(actual_field),moved_restores=moved_restores,join_restores=join_restores,named_loans=len(named),reborrows=sum(bool(x.get("reborrow_of")) for x in named.values()))
