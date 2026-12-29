"""Run from the source tree with a packaged compiler. Optional R73 for differential checking."""
import itertools,json,os,subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
prior=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
os.chdir(root)
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*cmd,rc=0,**kw):
    p=sp.run(cmd,timeout=45,capture_output=True,text=True,**kw)
    assert p.returncode==rc,(cmd,p.returncode,p.stderr[:400])
    return p.stdout
assert run(exe,'run','examples/r74/sets.idiom')=='3\nAli\nAda\n1\n'
assert run(exe,'run','examples/r74/cities.idiom')=='2\nEast\n'
assert run(sys.executable,'tools/custom-map.py','Places','Coordinates','PointKey','samePoint')==Path('examples/r74/Places.idiom').read_text()
print('PASS generic sets and record-key specialization',flush=True)
with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    source=d/'candidate.idiom'
    out=d/'out.c'
    def accepts(compiler,text):
        source.write_text(text)
        out.write_text('preserved')
        p=sp.run([compiler,'emit',source,out],timeout=15,capture_output=True)
        assert p.returncode in (0,2) and (out.read_text()=='preserved')==(p.returncode==2),(text,p.stderr[:200])
        return p.returncode==0
    base=Path('examples/r70/messages.idiom').read_text().split('            create message of type')[0]
    actions=['receive from messages','join task worker','cancel task worker','close channel messages']
    accepted=0
    for n in range(1,4):
        for seq in itertools.product(actions,repeat=n):
            text=base+''.join('            '+s+'\n' for s in seq)
            result=accepts(exe,text)
            if prior:assert result==accepts(prior,text),seq
            accepted+=result
    assert accepted>0 and accepted<84
    print('PASS 84 producer sequences',accepted,'accepted',flush=True)
    recovery=Path('tests/e6_r14_alias_composition/recovery.idiom').read_text()
    assert not accepts(exe,recovery.replace('verify independent_reader is 5','verify child_reader is 5'))
    assert not accepts(exe,recovery.replace('show first_value','show writer_loan'))
    assert run(exe,'run','tests/e6_r14_alias_composition/recovery.idiom')=='7\n'
    print('PASS handler loan boundaries',flush=True)
    link=[sys.executable,'tools/resource-link.py']
    options=['--compiler',exe,'--store',d/'store']
    source.write_bytes(Path('examples/r74/mixed.idiom').read_bytes())
    run(*link,'pack',source,*options)
    source.unlink()
    client=Path('tests/r65/client.idiom').read_text()
    source.write_text(client)
    opts=[*options,'--require','mixed','-o',d/'client']
    run(*link,'link',source,*opts)
    assert run(d/'client')=='0\n42\n0\n-1\n0\n0\n0\n'
    (d/'client').unlink()
    source.write_text(client.replace('42 and b','42 and a'))
    run(*link,'link',source,*opts,rc=1)
    assert not (d/'client').exists()
    print('PASS independent mixed provider and rejected alias',flush=True)
    (d/'idiom.toml').touch()
    (d/'src').mkdir()
    f=d/'src/main.idiom'
    f.write_text('module Demo contains\n    routine main of type action implements\n        show 1\n')
    env=dict(os.environ,PATH='/nonexistent')
    for args in [('lint',),('format','--check')]:
        run(exe,*args,cwd=d,env=env)
    f.write_text(f.read_text().replace('show 1','show   1'))
    run(exe,'format','--check',cwd=d,env=env,rc=1)
    assert 'show   1' in f.read_text()
    print('PASS native project checks without Python',flush=True)
    jobs=[['echo','ok'],['sleep','3']]
    data=json.loads(run(exe,'capture','--parallel','0.3',input=json.dumps(jobs),rc=124))
    assert data[0]['stdout']=='ok\n' and not data[0]['cancelled'] and data[1]['cancelled']
    print('PASS parallel process deadline and output isolation')
    import re
    bundle=d/'debug'
    debug=[sys.executable,'tools/debug-lines.py']
    run(*debug,'build',exe,'examples/r70/messages.idiom',bundle)
    assert run(bundle/'program')=='42\n0\n'
    lines=run('readelf','--debug-dump=decodedline',bundle/'program')
    address=re.search(r'source\.idiom\s+3\s+(0x[0-9a-f]+)',lines)[1]
    assert 'send 42 into outgoing' in run(*debug,'locate',bundle,address)
    print('PASS original task instruction address mapping')
    normal=Path('examples/r70/operations.idiom').read_text()
    for old,new,diagnostic,hint in [
        ('join task worker','join task taking worker','S0-P002|9|23','without taking'),
        ('join task worker','cancel task taking worker','S0-P002|9|25','without taking'),
        ('receive from messages','receive channel messages','S0-P004|8|13','receive from NAME'),
        ('receive from messages','show receive from messages','S0-P004|8|13','Remove show'),
        ('join task worker','show join task worker','S0-P004|9|13','Remove show'),
        ('receive from messages','create message set to receive from messages','S0-P001|8|28','explicitly')]:
        source.write_text(normal.replace(old,new))
        p=sp.run([exe,'diagnose',source],capture_output=True,text=True,timeout=20)
        assert p.returncode==2 and diagnostic in p.stderr and hint in p.stderr,(new,p.stderr)
    print('PASS six syntax diagnostic locations and hints')
    publish=[sys.executable,'tools/binary-contract.py','publish',exe]
    bundle1,bundle2=d/'identity.bundle',d/'mixed.bundle'
    source.write_bytes(Path('tests/r64/identity.idiom').read_bytes())
    run(*publish,bundle1,source,'identity','FileResource','TcpResource')
    source.write_bytes(Path('tests/r68/mixed.idiom').read_bytes())
    run(*publish,bundle2,source,'mixed','FileResource,integer')
    source.unlink()
    store=d/'providers'
    install=[sys.executable,'tools/install-contracts.py',exe,store,'--provider',bundle1,'identity','FileResource','--provider',bundle2,'mixed']
    run(*install,'FileResource,boolean',rc=2)
    assert not store.exists()
    run(*install,'FileResource,integer')
    assert sorted(p.name for p in store.iterdir())==['identity.o','identity.r60','mixed.o','mixed.r60']
    run(exe,'resource-link','tests/r65/client.idiom',store,d/'linked','mixed')
    assert run(d/'linked')=='0\n42\n0\n-1\n0\n0\n0\n'
    print('PASS multi-provider installation and rollback on missing specialization')
    import runpy
    verify=runpy.run_path('tools/loan-proof.py')['verify']
    for fixture in ('independent','shared_field','shared_chain','recovery'):
        example=Path('tests/e6_r14_alias_composition')/(fixture+'.idiom')
        report=json.loads(run(sys.executable,'tools/loan-proof.py',exe,example,d/(fixture+'.c')))
        assert report['exceptional_loan_exits']==int(fixture=='recovery')
        proof=d/(fixture+'.json')
        run(exe,'semantic','--ownership-required',example,proof)
        corrupted=json.loads(proof.read_text())
        corrupted['lexical_loans'][-1]['exit_edges']=[]
        try:verify(corrupted)
        except ValueError:pass
        else:raise AssertionError('accepted missing cleanup edge')
    print('PASS four checked loan publications and four rejected proof corruptions')
