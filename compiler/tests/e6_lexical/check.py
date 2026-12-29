#!/usr/bin/env python3
"""Native lexical resource scope tests; independent source-span and CFG replay."""
import argparse, collections, importlib.util, json, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('resource_tests',HERE.parent/'e6_native_resource'/'check.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
POS={
'normal':'0\nlexical cleanup passed', 'nested':'0\n0\nnested cleanup passed',
'early_return':'return cleanup passed','nested_return':'nested return passed',
'exception_forward':'forwarded cleanup passed','call_exception':'call forwarding passed',
'loop_cleanup':'loop cleanup passed','loop_transfer':'loop transfer cleanup passed',
'break_cleanup':'break cleanup passed','move_close':'native resources passed',
'transfer_cleanup':'transfer cleanup passed','branch_move_restore':'0\nmove cleanup passed',
'empty_resource_scope':'scope without resources','empty_outer':'empty outer forwarded',
'late_outer':'0\n0\nlate outer passed','branch_close':'0\n0', 'uncaught':None,
'mixed_ownership':'mixed ownership passed','mixed_frame':'inner recovered\n0\nouter disposed','mixed_return':'mixed return passed','typed_issue_forward':'typed issue forwarding passed'}
NEG={'branch_close_bad':'E6R-OWN002','copy_bad':'E6R-T002','cross_scope_bad':'E6R-OWN002',
     'escape_bad':'E6R-SCOPE001','loop_close_bad':'E6R-OWN002','mixed_ownership_bad':'E6B-OWN001'}
def replay(j, src):
    g=j['operation_cfg'];assert g['ordinary_gate'] and not g['unlinked_expressions']
    edges=g['edges'];blocks={b['id']:b for b in j['blocks']};ex={e['id']:e for e in j['expressions']};bindings={b['id']:b for b in j['bindings']};sites={s['id']:s for s in j['sites']}
    lines=src.read_text().splitlines();indent=lambda s:len(s)-len(s.lstrip())
    operations=[e for e in ex.values() if 'resource_operation' in e];cleanup=g['resource_cleanup_edges'];scopes={};events={};owner_ids={}
    def span(owner,scope):
        b=blocks[owner];start=b['line'];head=lines[start-1];level=indent(head);kind=b['kind'];assert kind in ('Attempt','ResourceScope')
        assert head.strip()==('resources' if kind=='ResourceScope' else 'attempt'),(head,kind)
        end=next((i+1 for i in range(start,len(lines)) if lines[i].strip() and indent(lines[i])<=level),len(lines)+1)
        if scope in scopes:assert scopes[scope]==(owner,start,end,level,kind)
        scopes[scope]=(owner,start,end,level,kind);assert owner not in owner_ids or owner_ids[owner]==scope;owner_ids[owner]=scope
    for e in operations:
        r=e['resource_operation'];s=r['source_binding'];d=r['destination_binding'];k=r['kind'];scope=r['scope'];span(r['cleanup_owner'],scope)
        assert r['nominal_type']=='FileResource' and r['cleanup_policy']=='protected-frame-lifo'
        assert sites[e['id']]['issue']=='FileResourceFailure' and any(x['from']==e['id'] and x['issue']=='FileResourceFailure' for x in edges)
        if k!='open':
            assert bindings[s]['type']=='FileResource' and bindings[s]['scope']==scope and ex[e['children'][0]]['binding']==s
            events.setdefault(s,{})[e['id']]='move' if k in ('move','close') else 'read'
        else:assert s==-1
        if k in ('open','move'):
            assert d==e['block'] and bindings[d]['scope']==scope and bindings[d]['type']=='FileResource'
            events.setdefault(d,{})[d]='initialize'
        else:assert d==-1
    # A resource-free lexical scope still installs a forwarding frame. Its owner
    # must be present even though there are no resource declarations to identify its AST body.
    for owner,b in blocks.items():
        if b['kind']=='ResourceScope':
            records=[x for x in cleanup if x['cleanup_owner']==owner]
            assert records,owner
            assert len({x['scope'] for x in records})==1
            span(owner,records[0]['scope'])
    def inside(v,scope):
        if v<0:return False
        b=blocks[ex[v]['block']] if v in ex else blocks[v]
        _,start,end,_,_=scopes[scope];return start<b['line']<end
    expected=[]
    for e in edges:
        exited=sorted((scope for scope in scopes if inside(e['from'],scope) and not inside(e['to'],scope)),key=lambda scope:scopes[scope][3],reverse=True)
        for order,scope in enumerate(exited):
            owner,_,_,_,kind=scopes[scope]
            expected.append((scope,owner,e['from'],e['to'],e['kind'],e['issue'],order,'restore-lexical-frame' if kind=='ResourceScope' else 'restore-protected-frame'))
    actual=[tuple(x[k] for k in ('scope','cleanup_owner','from','to','kind','issue','order','action')) for x in cleanup]
    assert expected==actual,(expected,actual)
    reported={(x['binding'],x['site'],x['kind']):x['before_mask'] for x in g['resource_access_states']};computed={}
    for b,ev in events.items():
        scope=bindings[b]['scope'];rid=bindings[b]['routine'];state={};change=True
        while change:
            change=False
            for e in edges:
                if e['routine']!=rid or e['to']<0:continue
                u,v=e['from'],e['to'];before=1 if u<0 else state.get(u,0)
                if not before:continue
                if not inside(u,scope) or not inside(v,scope):after=1
                elif not e['issue'] and ev.get(u)=='move':after=4
                elif not e['issue'] and ev.get(u)=='initialize':after=2
                else:after=before
                new=state.get(v,0)|after
                if new!=state.get(v,0):state[v]=new;change=True
        for site,kind in ev.items():
            before=state.get(site,0)
            if before:computed[b,site,kind]=before;assert kind=='initialize' or before==2
    assert computed==reported,(computed,reported)
    return dict(resource_operations=len(operations),state_replays=len(reported),ordered_cleanup_steps=len(actual),multi_scope_steps=sum(x[6]>0 for x in actual),lexical_scopes=sum(x[4]=='ResourceScope' for x in scopes.values()))
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();c=a.compiler.resolve();a.output.parent.mkdir(parents=True,exist_ok=True);rows=[]
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name in sorted(POS.keys()|NEG.keys()):
            src=HERE/(name+'.idiom');row={'case':name,'passed':False};dest=w/(name+'.c');rep=w/(name+'.json');default=w/(name+'-default.c')
            try:
                if name in POS:
                    old.ok(old.run([c,'emit','--ownership-required',src,dest]));old.ok(old.run([c,'emit',src,default]));assert dest.read_bytes()==default.read_bytes()
                    old.ok(old.run([c,'semantic','--ownership-required',src,rep]));j=json.loads(rep.read_text());row.update(replay(j,src))
                    # No-escaping mode enforces that main cannot leak a checked issue;
                    # ordinary strict admission permits such a program to propagate it.
                    main=next(r for r in j['routines'] if r['name']=='main');z=old.run([c,'check','--no-escaping',src])
                    if main['escaping_issues']:assert z.returncode!=0 and b'E6A-EFFECT001' in z.stdout+z.stderr,z
                    else:old.ok(z)
                    for cc in ('gcc','clang'):
                        for san in (False,True):
                            exe=w/(name+cc+str(san));old.ok(old.run([cc,*old.FLAGS,*(old.SAN if san else []),dest,'-o',exe]));z=old.run([exe],limit=True)
                            if POS[name] is None:
                                assert z.returncode==70 and not z.stdout and z.stderr==b'IDIOM-UNHANDLED-ISSUE: FileResourceFailure: cannot open file\n',z
                            else:
                                old.ok(z);assert z.stdout==(POS[name]+'\n').encode() and not z.stderr,z
                    row.update(native_lanes=2,sanitizer_lanes=2,strict_accepted=True)
                    (a.output.parent/(name+'.c')).write_bytes(dest.read_bytes());(a.output.parent/(name+'.semantic.json')).write_bytes(rep.read_bytes())
                else:
                    for mode in ([],['--ownership-required']):
                        for cmd in ('check','emit'):
                            z=old.run([c,cmd,*mode,src,*([dest] if cmd=='emit' else [])]);assert z.returncode!=0 and NEG[name].encode() in z.stdout+z.stderr and not dest.exists(),z
                    row['diagnostic']=NEG[name]
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows) for k in ('native_lanes','sanitizer_lanes','resource_operations','state_replays','ordered_cleanup_steps','multi_scope_steps','lexical_scopes','strict_accepted')},'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())
