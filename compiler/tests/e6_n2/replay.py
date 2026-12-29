"""Independent finite-set replay of native field access dataflow (not production)."""
import argparse, collections, concurrent.futures, json, subprocess, tempfile
from pathlib import Path
from idiom.operation_ownership_diff import compare
ROOT=Path(__file__).resolve().parents[2]

def replay(j):
    base=compare(j)
    assert base['complete'] and base['native_states_matched'] and not base['violations'],base
    graph=j['operation_cfg']; blocks={b['id']:b for b in j['blocks']}; exprs={e['id']:e for e in j['expressions']}; bindings={b['id']:b for b in j['bindings']}
    scopes={f['binding']:{s['block'] for s in f['states']} for f in j['value_flows']}
    root_actions={(r['binding'],r['site']):r['kind'] for r in base['access_states'] if r['kind'] in ('move','initialize','reset')}
    field_events=collections.defaultdict(dict)
    for e in exprs.values():
        if e['kind']=='Field' and e.get('ownership_path'):
            p=e['ownership_path']; cur=e; depth=0
            while cur['kind']=='Field':
                depth+=1;cur=exprs[cur['children'][0]]
            assert cur['kind']=='Name' and cur['binding']==p['binding'] and depth==len(p['fields'])
            field_events[p['binding']][e['id']]=(tuple(p['fields']),'field-read')
    for b in blocks.values():
        if b['kind']=='SetField':field_events[b['binding_id']][b['id']]=((b['field'],),'mutate')
    outgoing=collections.defaultdict(list)
    for e in graph['edges']:outgoing[e['routine'],e['from']].append(e)
    expected={}
    for bid,events in field_events.items():
        b=bindings[bid]; rid=b['routine']; inside=lambda n:n>=0 and (exprs[n]['block'] if n in exprs else n) in scopes[bid]
        for path in {v[0] for v in events.values()}:
            states=collections.defaultdict(set);states[-3]={1}; work=collections.deque([-3]); queued={-3}
            while work:
                origin=work.popleft();queued.remove(origin)
                for edge in outgoing[rid,origin]:
                    target=edge['to']
                    if target<0:continue
                    result=set(states[origin])
                    if not inside(origin):result={2 if b['role']=='parameter' else 1}
                    elif not edge['issue']:
                        k=root_actions.get((bid,origin))
                        if k=='move':result={4}
                        elif k in ('initialize','reset'):result={2}
                        elif origin in events:
                            prefix,kind=events[origin]
                            if kind=='mutate' and path[:len(prefix)]==prefix:result={2}
                    if not inside(target):result={1}
                    if not result<=states[target]:
                        states[target].update(result)
                        if target not in queued:queued.add(target);work.append(target)
            for site,(p,k) in events.items():
                if p!=path or not states[site]:continue
                assert states[site]=={2},(bid,site,path,states[site])
                expected[(bid,site,k,'/'+ '/'.join(path))]=sum(states[site])
    rows=graph['field_access_states']; actual={(r['binding'],r['site'],r['kind'],r['path_key']):r['before_mask'] for r in rows}
    assert len(actual)==len(rows),'duplicate access records'
    assert actual==expected,{'missing':sorted(expected.keys()-actual.keys()),'extra':sorted(actual.keys()-expected.keys()),'mismatch':[k for k in actual.keys()&expected.keys() if actual[k]!=expected[k]]}
    return len(actual),base['state_comparisons']

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--history',type=Path,required=True);a=p.parse_args();compiler=a.compiler.resolve();parent=a.parent.resolve()
    cases=[r['case'] for r in json.loads(a.history.read_text())['results'] if r['candidate_exit']==0]+['tests/e6_native_closure/paths.idiom','tests/e6_n2/field_reset.idiom']
    def one(case):
        row={'case':case,'passed':False}
        try:
            with tempfile.TemporaryDirectory() as td:
                d=Path(td)
                def report(exe,name):
                    z=subprocess.run([str(exe),'semantic','--expressions',str(ROOT/case),str(d/name)],capture_output=True,timeout=60);assert z.returncode==0,z
                    return json.loads((d/name).read_text())
                old=report(parent,'old');new=report(compiler,'new');g=new['operation_cfg'];row['gate']=g['ordinary_gate']
                if row['gate']:
                    row['field_states'],row['root_states']=replay(new)
                    g.pop('field_access_states')
                assert new==old,'non-additive semantic report drift'
                row['passed']=True
        except Exception as e:row['error']=repr(e)
        return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: rows=list(pool.map(one,cases))
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'gated':sum(r.get('gate',False) for r in rows),'field_states':sum(r.get('field_states',0) for r in rows),'root_states':sum(r.get('root_states',0) for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=result['cases'])
if __name__=='__main__':raise SystemExit(main())
