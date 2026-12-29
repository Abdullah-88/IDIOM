#!/usr/bin/env python3
"""Independent replay of resource-binding exit masks; module namespace tests.
No Python in production compilation. Source spans independently identify scope membership.
"""
import argparse, collections, importlib.util, json, subprocess, os
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('family',HERE.parent/'e6_family'/'check.py'); fam=importlib.util.module_from_spec(spec);spec.loader.exec_module(fam)
old=fam.old
KEYS=('binding','scope','from','to','kind','issue','nominal_type','before_mask','exit_mask','disposal')
def replay(j, src):
    g=j['operation_cfg']; edges=g['edges']; ex={x['id']:x for x in j['expressions']}; blocks={x['id']:x for x in j['blocks']}; bindings={x['id']:x for x in j['bindings']}; scopes={}; events=collections.defaultdict(dict); lines=src.read_text().splitlines()
    indent=lambda s:len(s)-len(s.lstrip())
    for e in ex.values():
        r=e.get('resource_operation')
        if not r:continue
        s,d,k,scope,owner=(r[x] for x in ('source_binding','destination_binding','kind','scope','cleanup_owner'))
        start=blocks[owner]['line']; level=indent(lines[start-1]); assert lines[start-1].strip() in ('attempt','resources')
        end=next((i+1 for i in range(start,len(lines)) if lines[i].strip() and indent(lines[i])<=level),len(lines)+1)
        scopes[scope]=(start,end)
        if s>=0: events[s][e['id']]=k
        if d>=0: events[d][d]='initialize'
    def inside(v,scope):
        if v<0:return False
        block=blocks[ex[v]['block']] if v in ex else blocks[v];lo,hi=scopes[scope]
        return lo<block['line']<hi
    want=[]
    for b,ev in events.items():
        binding=bindings[b];scope=binding['scope'];rid=binding['routine'];state={};change=True
        def commit(before, edge):
            op=ev.get(edge['from'])
            if edge['issue'] and op!='close':return before
            if op in ('move','close'):return 4
            if op=='initialize':return 2
            return before
        while change:
            change=False
            for edge in edges:
                if edge['routine']!=rid or edge['to']<0:continue
                u,v=edge['from'],edge['to'];before=1 if u<0 else state.get(u,0)
                if not before:continue
                after=commit(before,edge) if inside(u,scope) and inside(v,scope) else 1
                new=state.get(v,0)|after
                if new!=state.get(v,0):state[v]=new;change=True
        for edge in edges:
            u,v=edge['from'],edge['to'];before=state.get(u,0)
            if edge['routine']!=rid or not before or not inside(u,scope) or inside(v,scope):continue
            after=commit(before,edge);disposal='live' if after==2 else 'conditional' if after&2 else 'none'
            want.append((b,scope,u,v,edge['kind'],edge['issue'],binding['type'],before,after,disposal))
    actual=[tuple(x[k] for k in KEYS) for x in g['resource_cleanup_binding_states']]
    assert collections.Counter(want)==collections.Counter(actual),(collections.Counter(want)-collections.Counter(actual),collections.Counter(actual)-collections.Counter(want))
    obligations={(x['scope'],x['from'],x['to'],x['kind'],x['issue']) for x in g['resource_cleanup_edges']}
    assert all((r[1],r[2],r[3],r[4],r[5]) in obligations for r in actual)
    return dict(edge_states=len(actual),definitely_live=sum(r[-1]=='live' for r in actual),conditional=sum(r[-1]=='conditional' for r in actual),no_disposal=sum(r[-1]=='none' for r in actual),close_failure=sum(r[5]=='FileResourceFailure' and r[7]==2 and r[8]==4 for r in actual))
def main():
    ap=argparse.ArgumentParser();ap.add_argument('compiler',type=Path);ap.add_argument('out',type=Path);ap.add_argument('--parent',type=Path);a=ap.parse_args();a.out.mkdir(parents=True,exist_ok=True);c=a.compiler.resolve();rows=[]
    pos={'qualified':'0\n-1\n0\n-1\n','reordered':'0\n-1\n0\n-1\n','local_same_name':'0\n-1\n','unique_import':'0\n','internal':'resource module passed\n'}
    neg={'cross_open':'S0-T004','cross_move':'S0-T004','ambiguous':'E3C-NS001','hidden':'E3-MOD010','forged':'E3C-NS003','private':'E3-MOD004','cross_scope':'E6R-OWN002'}
    for name in sorted(pos.keys()|neg.keys()):
        f=HERE/'modules'/(name+'.idiom'); row=dict(case=name,passed=False);dest=a.out/(name+'.c');plain=a.out/(name+'.default.c');rep=a.out/(name+'.json')
        try:
            z=old.run([c,'emit','--ownership-required',f,dest]);p=old.run([c,'emit',f,plain]);row.update(strict_rc=z.returncode,default_rc=p.returncode)
            if name in pos:
                old.ok(z);old.ok(p);assert dest.read_bytes()==plain.read_bytes();old.ok(old.run([c,'semantic','--ownership-required',f,rep]));j=json.loads(rep.read_text());rs=[e['resource_operation'] for e in j['expressions'] if 'resource_operation' in e];types={r['nominal_type'] for r in rs};row['types']=sorted(types)
                want={'qualified':{'Alpha','Beta'},'reordered':{'Alpha','Beta'},'local_same_name':{'Alpha','App'},'unique_import':{'Alpha'},'internal':{'ScopedFiles'}}[name]
                assert types=={f'e6r__E3CInternal_{len(m)}_{m}_Reader' for m in want},types
                bd={b['id']:b for b in j['bindings']};assert all(bd[r['source_binding']]['type']==r['nominal_type'] for r in rs if r['source_binding']>=0);assert all(bd[r['destination_binding']]['type']==r['nominal_type'] for r in rs if r['destination_binding']>=0)
                for e in j['operation_cfg']['resource_cleanup_edges']:
                    assert all(bd[s['binding']]['type']==s['nominal_type'] for s in e['typed_acquisitions'])
                for cc in ('gcc','clang'):
                    for san in (False,True):
                        exe=a.out/(name+'-'+cc+'-'+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),dest,'-o',exe]));r=old.run([exe],limit=True);old.ok(r);assert r.stdout==pos[name].encode() and not r.stderr,r;exe.unlink()
                row.update(native_lanes=2,sanitizer_lanes=2)
            else:
                assert z.returncode and p.returncode and not dest.exists() and not plain.exists() and neg[name].encode() in z.stdout+z.stderr,(z,p)
                row['diagnostic']=neg[name]
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    # Positive fixtures from every preceding resource checkpoint. Use source spans,
    # not compiler's cleanup projection, to independently derive expected exit masks.
    flow_spec=importlib.util.spec_from_file_location('flow',HERE.parent/'e6_resource_flow'/'check.py');flow=importlib.util.module_from_spec(flow_spec);flow_spec.loader.exec_module(flow)
    lex=fam.contract.lex;fixtures=[]
    for name in flow.POS: fixtures.append((HERE.parent/'e6_resource_flow' if (HERE.parent/'e6_resource_flow'/(name+'.idiom')).exists() else HERE.parent/'e6_native_resource')/(name+'.idiom'))
    fixtures.extend(HERE.parent/'e6_lexical'/(n+'.idiom') for n in lex.POS)
    fixtures.extend(HERE.parent/'e6_family'/(n+'.idiom') for n in fam.POS)
    fixtures.extend(HERE.parent/'e6_contract'/(n+'.idiom') for n in ('ordered','prefix'))
    for f in fixtures:
        name=f'{f.parent.name}-{f.stem}';row=dict(case=name,passed=False);rep=a.out/(name+'.json')
        try:
            old.ok(old.run([c,'semantic','--ownership-required',f,rep]));row.update(replay(json.loads(rep.read_text()),f))
            if a.parent:
                dest=a.out/(name+'.c');prior=a.out/(name+'.parent.c');old.ok(old.run([c,'emit','--ownership-required',f,dest]));old.ok(old.run([a.parent.resolve(),'emit','--ownership-required',f,prior]));assert dest.read_bytes()==prior.read_bytes();row['c99_parity']=1
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    keys=('native_lanes','sanitizer_lanes','edge_states','definitely_live','conditional','no_disposal','close_failure','c99_parity')
    result=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in keys},rows=rows);(a.out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())
