"""R79 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r79'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],text=True,timeout=45,capture_output=True)
    assert p.returncode in ((2,3) if fail else (0,)),(args,p.returncode,p.stderr[:300])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'bad.idiom'
    out=d/'output'
    def reject(s):
        unit.write_text(s)
        out.write_bytes(b'keep')
        for args in ([],['--ownership-required']):
            run('emit',*args,unit,out,fail=True)
            assert out.read_bytes()==b'keep'
    f=src/'mixed.idiom'
    run('semantic','--resource-cfg-check',f,out)
    nodes=json.loads(out.read_text())['graph_nodes']
    assert [int(n['dependencies'],16) for n in nodes]==[0,0,3,3],nodes
    assert nodes[0]['access']=='mixed' and nodes[0]['shared_locks']==['indexData']
    assert run('run',f)=='0\n'*4
    reject(f.read_text().replace('under lock entries','under lock indexData'))
    reject(f.read_text().replace('under lock entries','under lock entries after gamma'))
    print('PASS per-lock shared and exclusive access, duplicate lock and cycle refusal')
    f=src/'process.idiom'
    assert run('run',f)=='first argument second\nchild failed\n'
    s=f.read_text()
    unit.write_text(s.replace('/bin/echo','/dev/null/absent'))
    assert run('run',unit)=='cannot start process\n'
    unit.write_text(s.replace('first argument','a$b;*').replace('second"','"'))
    assert run('run',unit)=='a$b;* \nchild failed\n'
    reject(s.replace('"second"','second'))
    reject(s.replace('and "second"','and "second" extra'))
    reject(s.replace('await process child','show failure'))
    print('PASS argv boundaries, literal characters, checked exit, spawn failure and recovery visibility')
    store=d/'library'
    store.mkdir()
    provider=root/'examples/r75/providers'
    for name,deps in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        unit.write_text(((root/'examples/r77' if name=='observe' else provider)/(name+'.idiom')).read_text())
        run('resource-template',unit,store,name,*deps)
        unit.unlink()
    client=provider/'client.idiom'
    args=['resource-instantiate',client,store,d/'consumer','observe']
    binds=['observe:Owned=FileResource,Witness=FileResource','identity:T=FileResource','relay:T=FileResource']
    run(*args,*binds)
    assert sp.check_output([d/'consumer'],timeout=5)==b'0\n-1\n0\n0\n'
    assert len(list(store.iterdir()))==3
    args[3]=d/'failed'
    for invalid in [binds[:-1],binds+binds[:1],binds[:2]+['relay:T=integer'],binds+['extra:T=integer']]:
        run(*args,*invalid,fail=True)
        assert not args[3].exists()
    child=store/'identity.idt'
    raw=child.read_bytes()
    child.write_bytes(raw[:-1]+b'!')
    run(*args,*binds,fail=True)
    assert not args[3].exists()
    child.unlink()
    unit.write_text((provider/'identity.idiom').read_text().replace('Identity','Replacement'))
    run('resource-template',unit,store,'identity')
    run(*args,*binds,fail=True)
    assert not args[3].exists()
    print('PASS consumer specialization, pinned dependencies, source deletion and damaged or stale edge rejection')
    f=src/'forward.idiom'
    assert run('run',f)=='0\n0\n'
    run('semantic','--resource-cfg-check',f,out)
    assert sum(x['op']=='return-view' for x in json.loads(out.read_text())['typed_decisions'])==2
    s=f.read_text()
    for old,new in [('other and source','source and other'),('other and source','source and source'),
                    ('other and source','source'),('other and source','unknown and source'),
                    ('chooseSecond taking other','forwardView taking other'),('close at leftFile','close at rightFile')]:
        reject(s.replace(old,new))
    print('PASS transitive reordered borrowed return and six invalid flows')
    run('resource-pack',provider/'identity.idiom',store,'identity','--type=T=FileResource')
    run('resource-pack',provider/'relay.idiom',store,'relay','--type=T=FileResource','identity')
    run('resource-pack',root/'examples/r77/observe.idiom',store,'observe','--type=Owned=FileResource,Witness=FileResource','relay')
    items=json.loads(run('resource-inspect',store,'observe'))['units']
    assert [u['name'] for u in items]==['observe','relay','identity']
    assert [a['mode'] for a in items[0]['parameters']]==['consuming','borrowed']
    (store/'identity.o').write_bytes(b'bad')
    assert not run('resource-inspect',store,'observe',fail=True)
    print('PASS interface inspection verifies full object closure before JSON output')
    f=src/'snapshots.idiom'
    assert run('run',f)=='before\ntrue\n1\nafter\nfalse\n2\nbefore\ntrue\n1\n'
    s=f.read_text()
    reject(s.replace('mutable current','current'))
    reject(s.replace('current to replacement','current to first'))
    reject(s.replace('set current to replacement','create view of type borrowed Body set to content from current\n        set current to replacement'))
    print('PASS independent record snapshots, assignment checks and active loan exclusion')
    bundle=d/'debug'
    run('debug','--build',src/'process.idiom',bundle)
    rows=run('debug','--source',bundle)
    assert 'source.idiom:4 ' in rows and 'source.idiom:9 ' in rows,rows
    assert 'source.idiom' in run('debug','--lines',bundle)
    assert sp.check_output([bundle/'program'],timeout=5)==b'first argument second\nchild failed\n'
    print('PASS pinned async debug bundle, IDIOM source lines and executable')
    f=src/'retry.idiom'
    assert run('run',f)=='cannot start process\nrecovered\n'
    run('semantic','--resource-cfg-check',f,out)
    data=json.loads(out.read_text())
    assert [g['transitions'] for g in data['scopes']]==['PAPBpBpA','PApA']
    reject(f.read_text().replace('cancel process worker',''))
    reject(f.read_text().replace('await process worker','await process child'))
    reject(f.read_text().replace('show message from failure',''))
    print('PASS scope isolation, checked rollback and handle reuse after failure')
