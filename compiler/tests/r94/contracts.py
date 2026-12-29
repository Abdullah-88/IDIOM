from pathlib import Path
import tempfile,sys,subprocess as sp,os,hashlib
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
def run(*args,bad=False):
    p=sp.run([exe,*args],env=dict(os.environ,PATH='/usr/bin:/bin') if args[0]=='borrow-export' else None,capture_output=True,timeout=60)
    assert (p.returncode>0 if bad else p.returncode==0),(args,p)
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    provider=d/'provide.idiom'
    client=d/'client.idiom'
    contract=d/'ctor.idb'
    store=d/'installed'
    store.mkdir()
    binary=d/'client'
    source=(root/'examples/r93/provider.idiom').read_text()
    provider.write_text(source)
    client.write_bytes((root/'examples/r93/client.idiom').read_bytes())
    run('borrow-export',provider,contract)
    raw=contract.read_bytes()
    assert b'first' not in raw and b'giving back' not in raw and raw.startswith(b'BORROW1')
    run('borrow-export',provider,contract,bad=True)
    assert contract.read_bytes()==raw
    provider.unlink()
    contract=contract.rename(store/contract.name)
    run('borrow-use',contract,client,'check')
    assert run('borrow-use',contract,client,'run')==b'-1\n-1\n'
    run('borrow-use',contract,client,'build',binary)
    assert sp.check_output([binary])==b'-1\n-1\n'
    print('PASS native borrowed constructor export, relocation, check, run and independent executable')
    for i in [0,8,136,137,138,170]:
        data=bytearray(raw)
        data[i]=255
        data[-65:-1]=hashlib.sha256(data[:-65]).hexdigest().encode()
        contract.write_bytes(data)
        run('borrow-use',contract,client,'build',d/'bad',bad=True)
        assert not (d/'bad').exists()
    for bad in [raw[:-1],raw+b'x',raw[:-2]+b'XX']:
        contract.write_bytes(bad)
        run('borrow-use',contract,client,'check',bad=True)
    contract.unlink()
    for old,new in [('as first','as absent'),('secondary','primary'),('borrowed FileResource','FileResource'),('primary as first','primary as first\n            show first')]:
        provider.write_text(source.replace(old,new))
        run('borrow-export',provider,contract,bad=True)
        assert not contract.exists()
    print('PASS malformed origins, bad provider declarations, truncated and corrupted contracts')
