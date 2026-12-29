"""Local return contracts, graph reachability, snapshots and named specialization."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r77'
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
    f=src/'reference.idiom'
    assert run('run',f)=='0\n0\n0\n'
    run('semantic','--resource-cfg-check',f,out)
    data=json.loads(out.read_text())
    assert sum(e['op']=='return-view' for e in data['typed_decisions'])==1
    for old,new in [('give back original','give back unknown'),('giving back borrowed','giving back'),
                    ('original of type borrowed','original of type'),('give back original','show read resource close at original\n        give back original'),
                    ('second of type borrowed','second of type'),('referenceOf taking first','referenceOf taking first and source'),
                    ('perform forwardFile taking second','show read resource close at source'),('show read resource close at source','show read resource byte at second'),
                    ('referenceOf taking input','referenceOf taking missing')]:
        assert old in f.read_text()
        reject(f.read_text().replace(old,new))
    print('PASS projection, proof and nine invalid lifetime cases')
    f=root/'tests/r61/mutual.idiom'
    run('semantic','--resource-cfg-check',f,out)
    data=json.loads(out.read_text())
    assert [int(x['reachable'],16) for x in data['routines']]==[3,3,3]
    reject(f.read_text().replace('remaining minus 1','remaining'))
    print('PASS mutual recursion reachability and rejected non-decreasing recursion')
    f=src/'records.idiom'
    assert run('run',f)=='ready\ntrue\n0\n1\nready\ntrue\n0\n10\nready\ntrue\n0\n100\n'
    reject(f.read_text().replace('readyFlag as true','readyFlag as 1'))
    reject(f.read_text().replace('readyFlag as flag','readyFlag as title'))
    print('PASS boolean snapshot and wrong-family refusal')
    store=d/'store'
    store.mkdir()
    providers=root/'examples/r75/providers'
    run('resource-pack',providers/'identity.idiom',store,'identity','--type=FileResource')
    run('resource-pack',providers/'relay.idiom',store,'relay','--type=FileResource','identity')
    unit.write_text((src/'observe.idiom').read_text())
    run('resource-pack',unit,store,'observe','--type=FileResource,FileResource','relay')
    unit.unlink()
    run('resource-link',providers/'client.idiom',store,d/'client','observe')
    assert sp.check_output([d/'client'],timeout=5)==b'0\n-1\n0\n0\n'
    print('PASS named generic specialization and transitive resource link')
