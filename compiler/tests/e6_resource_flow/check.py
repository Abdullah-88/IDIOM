#!/usr/bin/env python3
"""Independent source-scope and CFG replay; native compiler is the implementation."""
import argparse, importlib.util, json, os, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'e6_native_resource'
spec=importlib.util.spec_from_file_location('inherited',OLD/'check.py'); old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
POS={**old.POS,'nested_use':'0','branch_close':'0\n0','branch_read_else':'0\n0','loop_read':'0','loop_break_close':'0','branch_return':'branch return passed','branch_cleanup_stress':'branch cleanup passed','branch_exception':'branch exception passed','mixed_ownership':'mixed ownership passed','unsupported_loop_bad':'1\n0'}
# R53 admits the legacy resource-free iterator fixture, whose name is
# retained for historical evidence. The overlap suite still rejects
# actual resource operations and nested iterators inside that region.
NEG={k:v for k,v in old.NEG.items() if k not in ('nested_use','unsupported_loop_bad')}
NEG.update(branch_join_bad='E6R-OWN002',loop_close_bad='E6R-OWN002',loop_join_bad='E6R-OWN002',nested_acquire_bad='E6R-T002',mixed_ownership_bad='E6B-OWN001')
def replay(j,src):
    g=j['operation_cfg']; assert g['ordinary_gate'] and not g['unlinked_expressions']; edges=g['edges']; blocks={x['id']:x for x in j['blocks']}; ex={x['id']:x for x in j['expressions']}; bindings={x['id']:x for x in j['bindings']}; sites={x['id']:x for x in j['sites']}; ops=[x for x in ex.values() if 'resource_operation' in x]; assert ops
    lines=src.read_text().splitlines(); scopes={}; events={}
    for e in ops:
        r=e['resource_operation']; scope=r['scope']; owner=r['cleanup_owner']; k=r['kind']; s=r['source_binding']; d=r['destination_binding']; assert r['nominal_type']=='FileResource' and r['cleanup_policy']=='protected-frame-lifo'; assert blocks[owner]['kind']=='Attempt'; assert sites[e['id']]['issue']=='FileResourceFailure'; assert any(x['from']==e['id'] and x['issue']=='FileResourceFailure' for x in edges)
        start=blocks[owner]['line']; indent=len(lines[start-1])-len(lines[start-1].lstrip()); end=next(i+1 for i in range(start,len(lines)) if lines[i].strip().startswith('recover ') and len(lines[i])-len(lines[i].lstrip())==indent); scopes[scope]=(owner,start,end)
        if k!='open':
            assert bindings[s]['type']=='FileResource' and bindings[s]['scope']==scope and ex[e['children'][0]]['binding']==s
            events.setdefault(s,{})[e['id']]='move' if k in ('move','close') else 'read'
        else: assert s==-1
        if k in ('open','move'):
            assert d==e['block'] and bindings[d]['scope']==scope and bindings[d]['type']=='FileResource'; events.setdefault(d,{})[d]='initialize'
        else: assert d==-1
    # Iterator collection snapshots are graph vertices but not expression or
    # statement IDs. Validate their lexical attribution before replay.
    snapshots={x['id']:x['block'] for x in g.get('snapshot_entries',[])}
    assert len(snapshots)==len(g.get('snapshot_entries',[]))
    for snapshot in g.get('snapshot_entries',[]):
        assert snapshot['id'] not in blocks and snapshot['id'] not in ex
        b=blocks[snapshot['block']]; assert b['kind']=='For' and b['routine']==snapshot['routine']
        assert bindings[snapshot['binding']]['name']==snapshot['collection']
        assert lines[b['line']-1].strip().startswith('for every ')
        assert any(e['from']==snapshot['id'] and e['to']==b['id'] and e['kind']=='snapshot' for e in edges)
    def inside(v,scope):
        if v<0:return False
        b=blocks[ex[v]['block']] if v in ex else blocks[snapshots.get(v,v)]
        _,start,end=scopes[scope];return start<b['line']<end
    expected={(scope,owner,e['from'],e['to'],e['kind'],e['issue']) for scope,(owner,_,_) in scopes.items() for e in edges if inside(e['from'],scope) and not inside(e['to'],scope)}
    actual={(x['scope'],x['cleanup_owner'],x['from'],x['to'],x['kind'],x['issue']) for x in g['resource_cleanup_edges']}
    assert expected==actual,(expected-actual,actual-expected)
    assert len(actual)==len(g['resource_cleanup_edges']) and all(x['action']=='restore-protected-frame' for x in g['resource_cleanup_edges'])
    reported={(x['binding'],x['site'],x['kind']):x['before_mask'] for x in g['resource_access_states']}; computed={}
    for b,ev in events.items():
        scope=bindings[b]['scope']; rid=bindings[b]['routine']; state={}; change=True
        while change:
            change=False
            for e in edges:
                if e['routine']!=rid or e['to']<0:continue
                u,v=e['from'],e['to']; before=1 if u<0 else state.get(u,0)
                if not before:continue
                if not inside(u,scope) or not inside(v,scope): after=1
                elif not e['issue'] and ev.get(u)=='move':after=4
                elif not e['issue'] and ev.get(u)=='initialize':after=2
                else:after=before
                new=state.get(v,0)|after
                if new!=state.get(v,0):state[v]=new;change=True
        for site,kind in ev.items():
            before=state.get(site,0)
            if before:computed[b,site,kind]=before;assert kind=='initialize' or before==2
    assert computed==reported,(computed,reported)
    return len(ops),len(reported),len(actual)
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();c=a.compiler.resolve();a.output.parent.mkdir(parents=True,exist_ok=True);rows=[]
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name in sorted(POS.keys()|NEG.keys()):
            src=(HERE if (HERE/(name+'.idiom')).exists() else OLD)/(name+'.idiom'); row={'case':name,'passed':False};dest=w/(name+'.c');rep=w/(name+'.json'); default=w/(name+'-default.c')
            try:
                if name in POS:
                    expected=(POS[name]+'\n').encode();old.ok(old.run([c,'emit','--ownership-required',src,dest]));old.ok(old.run([c,'emit',src,default]));assert dest.read_bytes()==default.read_bytes();old.ok(old.run([c,'check','--semantic-check',src]));old.ok(old.run([c,'semantic','--ownership-required',src,rep]));j=json.loads(rep.read_text());ops,states,cleanup=replay(j,src);row.update(resource_operations=ops,state_replays=states,cleanup_edges=cleanup)
                    for cc in ('gcc','clang'):
                        for san in (False,True):
                            exe=w/(name+cc+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),dest,'-o',exe]));z=old.run([exe],limit=True);old.ok(z);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr,expected)
                    row.update(native_lanes=2,sanitizer_lanes=2,strict_accepted=True)
                    (a.output.parent/(name+'.c')).write_bytes(dest.read_bytes());(a.output.parent/(name+'.semantic.json')).write_bytes(rep.read_bytes())
                else:
                    for mode in ([],['--ownership-required']):
                        z=old.run([c,'check',*mode,src]);assert z.returncode!=0 and NEG[name].encode() in z.stdout+z.stderr,z
                        z=old.run([c,'emit',*mode,src,dest]);assert z.returncode!=0 and not dest.exists() and NEG[name].encode() in z.stdout+z.stderr,z
                    row['diagnostic']=NEG[name]
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in ('native_lanes','sanitizer_lanes','resource_operations','state_replays','cleanup_edges','strict_accepted')},'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())
