"""Native expression-CFG continuation tests. Python is a test oracle only."""
from __future__ import annotations
import argparse, collections, concurrent.futures, hashlib, json, os, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS


def run(args, cwd=ROOT, timeout=40):
    p = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def validate_graph(r):
    g = r['operation_cfg']; es = {e['id']:e for e in r['expressions']}; bs = {b['id']:b for b in r['blocks']}
    snapshots={v['id']:v for v in g.get('snapshot_entries',[])}
    vertices = es | bs | snapshots; entries = {e['block']: e['entry'] for e in g['statement_entries']}
    routines = {r['id']:r for r in r['routines']}
    edges = g['edges']; out = collections.defaultdict(list)
    for e in edges:
        assert e['routine'] in routines
        assert e['from'] == -3 or (e['from'] in vertices and vertices[e['from']]['routine']==e['routine']), e
        assert e['to'] in (-1,-2) or (e['to'] in vertices and vertices[e['to']]['routine']==e['routine']), e
        if e['issue']: assert e['kind'] in ('exception','exception-call'),e
        else: assert e['kind'] not in ('exception','exception-call'),e
        out[e['from']].append(e)
    assert set(entries)==set(bs)
    assert all(entry in vertices and vertices[entry]['routine']==bs[b]['routine'] for b,entry in entries.items())
    assert not g['unlinked_expressions'],g['unlinked_expressions']
    # Recursively compute expected ordered entry and check each operand edge.
    def entry(site):
        x=es[site]; return entry(x['children'][0]) if x['children'] else site
    def edge(a,b,k): return any(e['to']==b and e['kind']==k and not e['issue'] for e in out[a])
    for x in es.values():
        cs=x['children']; i=x['id']
        if cs: assert edge(cs[-1],i,'operation'),x
        for a,b in zip(cs,cs[1:]):
            if x['conditional_rhs']:
                op=x['operator']; take='and-true' if op=='and' else 'or-false'; skip='and-false' if op=='and' else 'or-true'
                assert edge(a,entry(b),take) and edge(a,i,skip),x
            else: assert edge(a,entry(b),'operand'),x
    # All normal statement-level transfers enter the first operand, not the commit.
    def sig(e):return(e['routine'],e['from'],e['to'],e['kind'],e['issue'])
    loops={v['block']:v['id'] for v in snapshots.values()}
    iterator_scopes={f['binding']:{v['block'] for v in f['states']} for f in r['value_flows'] if f['binding'] in loops}
    def normal_entry(e):
        src=e['from']; dst=e['to']
        return dst if dst in loops and (src==dst or src in iterator_scopes.get(dst,set())) else entries.get(dst,dst)
    inherited=collections.Counter((e['routine'],e['from'],normal_entry(e),e['kind'],'') for e in r['edges'] if not e['issue'])
    assert collections.Counter(sig(e) for e in edges if e['kind']=='snapshot')==collections.Counter((v['routine'],v['id'],v['block'],'snapshot','') for v in snapshots.values())
    actual=collections.Counter(sig(e) for e in edges if e['kind'] not in ('snapshot','operation','operand','commit','and-true','and-false','or-true','or-false','exception','exception-call'))
    assert inherited==actual,(inherited-actual,actual-inherited)
    # Exact site and issue multiset, including multiple calls in the same statement.
    sites=collections.Counter()
    for s in r['sites']:
        if s['issue']:sites[s['routine'],s['id'],'exception',s['issue']]+=1
        if s['callee']>=0:
            for issue in routines[s['callee']]['escaping_issues']:
                sites[s['routine'],s['id'],'exception-call',issue]+=1
    actual=collections.Counter((e['routine'],e['from'],e['kind'],e['issue']) for e in edges if e['issue'])
    assert sites==actual,(sites-actual,actual-sites)
    # Each exact exceptional edge targets the same handler as its inherited statement edge.
    stmt=lambda i:es[i]['block'] if i in es else i
    inverse=collections.Counter((e['routine'],stmt(e['from']),e['to'],e['kind'],e['issue']) for e in edges if e['issue'])
    expected=collections.Counter((e['routine'],e['from'],entries.get(e['to'],e['to']),e['kind'],e['issue']) for e in r['edges'] if e['issue'])
    assert inverse==expected,(inverse-expected,expected-inverse)
    return {'vertices':len(vertices),'edges':len(edges),'exception_edges':sum(bool(e['issue']) for e in edges),'ordinary_gate':g.get('ordinary_gate',False)}


def exception_order(r):
    """Independent reachability check: failing field 1 cannot execute field 2."""
    es={e['id']:e for e in r['expressions']}; main=next(x['id'] for x in r['routines'] if x['name']=='main')
    edges=[e for e in r['operation_cfg']['edges'] if e['routine']==main]
    fail=[e for e in edges if e['issue']=='Failure']; moves=[e for e in es.values() if e['routine']==main and e['kind']=='Move']; assert len(fail)==len(moves)==2
    for f,m in zip(sorted(fail,key=lambda e:e['from']),sorted(moves,key=lambda e:e['id'])):
        assert f['from'] in es and es[f['from']]['kind']=='Call'
    def reachable(a,b,normal=False):
        seen=set(); todo=[a]
        while todo:
            n=todo.pop()
            if n==b:return True
            if n in seen or n<0:continue
            seen.add(n);todo.extend(e['to'] for e in edges if e['from']==n and (not normal or not e['issue']))
        return False
    fail.sort(key=lambda e:e['from']);moves.sort(key=lambda e:e['id'])
    assert reachable(fail[0]['from'],moves[0]['id'],True)
    assert not reachable(fail[0]['to'],moves[0]['id'])
    assert reachable(moves[1]['id'],fail[1]['from'],True)
    assert not reachable(fail[1]['to'],moves[1]['id'])


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--compiler',type=Path,required=True);ap.add_argument('--parent',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--parent-root',type=Path,help='Original dialect source tree for syntax migration replay');ap.add_argument('--historical',action='store_true');ap.add_argument('--gate',action='store_true');ap.add_argument('--workers',type=int,default=3);a=ap.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve()
    # Full historical manifest (already delivered with parent); compare current parent bytes again.
    historical=json.loads((ROOT/'evidence/e6b/screen/language.json').read_text()); hist={r['case']:r['native']['exit']==0 for r in historical}
    fixtures=sorted(str(p.relative_to(ROOT)) for d in ('e6a','e6b','e6b_completion') for p in (ROOT/'tests'/d).glob('*.idiom'))+['tests/e4b/borrow.idiom','tests/e1/boolean_loop_borrow.idiom','tests/e5e/record_generic.idiom','tests/e5e/separate/main.idiom','tests/e5e/task_modules/main.idiom','tests/cases/attachments/move_build_field.idiom','tests/cases/scoped/branch_move.idiom']
    cases=sorted(set(fixtures)|(set(hist) if a.historical else set()))
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        def one(case):
            d=w/hashlib.sha256(case.encode()).hexdigest();d.mkdir();src=ROOT/case;res={'case':case,'pass':False};old=d/'old.c';new=d/'new.c';report=d/'report.json'
            try:
                p=run([parent,'emit',(a.parent_root.resolve()/case) if a.parent_root else src,old]);q=run([exe,'emit',src,new]);res['parent_exit']=p[0];res['candidate_exit']=q[0]
                if a.parent_root:
                    # Source columns change under member-first spelling; keep exit, stdout and diagnostic identity.
                    diag=lambda x: x.split(b'|')[1] if x.startswith(b'IDIOM-S1|') else x
                    assert (p[0],p[1],diag(p[2]))==(q[0],q[1],diag(q[2])),(p,q)
                else:assert p==q,(p,q)
                if p[0]==0:
                    assert old.read_bytes()==new.read_bytes(),'C99 differs'
                    z=run([exe,'semantic','--expressions',src,report]);assert z[0]==0,z
                    r=json.loads(report.read_text());res.update(validate_graph(r))
                    if case.endswith('/exception_order.idiom'):exception_order(r)
                    if a.gate and case in ('tests/e6b/merge_move.idiom','tests/e6b/conditional_move.idiom'):assert res['ordinary_gate']
                    if case in fixtures:
                        again=d/'again.json';assert run([exe,'semantic','--expressions',src,again])[0]==0;assert report.read_bytes()==again.read_bytes()
                res['pass']=True
            except (AssertionError,KeyError,ValueError,subprocess.TimeoutExpired) as err:res['error']=str(err)
            return res
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:rows=list(pool.map(one,cases))
    result={'compiler':str(exe),'parent':str(parent),'cases':len(rows),'passed':sum(x['pass'] for x in rows),'accepted':sum(x.get('candidate_exit')==0 for x in rows),'enforced':sum(x.get('ordinary_gate',False) for x in rows),'results':rows}
    a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='results'});print('failures:',[r for r in rows if not r['pass']]);return int(result['passed']!=len(rows))

if __name__=='__main__':raise SystemExit(main())
