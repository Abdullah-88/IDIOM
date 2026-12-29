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
    provider.write_text(source.replace('FileResource giving','FileResource and next of type borrowed FileResource giving').replace('secondary as first','secondary as next'))
    run('borrow-export',provider,d/'second')
    run('borrow-compose',contract,contract,d/'wrong',bad=True)
    run('borrow-compose',contract,d/'second',d/'both')
    assert contract.read_bytes()==(d/'both').read_bytes()
    assert run('borrow-use',d/'both',client,'run')==b'-1\n-1\n'
    r=root/'examples/r95'
    assert run('run',r/'channel.idiom','--','leaf')==b'leaf\n0\n'+b'parent\n1\nleaf\n0\n'*2
    assert run('run',r/'pool.idiom','--','65535','1','65536')==b'1\n2\n1\n2\n'
    run('run',r/'pool.idiom','--','256','1','256',bad=True)
    provider.write_bytes((r/'choose.idiom').read_bytes())
    run('resource-binary-template',provider,store,'observe')
    provider.unlink()
    run('resource-instantiate',r/'client.idiom',store,binary,'observe','observe:Owned=FileResource,Witness=FileResource')
    for args,val in [([],b'-1'),(['a','b'],b'0')]:
        got=sp.check_output([binary,*args])
        assert got==val+b'\n-1\n0\n0\n0\n',got
    print('PASS composed origins, bulk channel, sparse pool and runtime generic selector')
    assert run('run',r/'guard.idiom').decode()=='2\n\n0\n0\n6\n界éA\n0\n-1\n66\n2\n\n0\n'
    assert run('run',r/'tree.idiom','--','/dev/null','/dev/zero')==b'-1\n0\n'
    print('PASS nested disposer and consuming list merge')
    p=sp.run([sys.executable,root/'tools/step-r95.py',exe,r/'tree.idiom','/dev/null','/dev/zero'],input=b'break 16\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=40)
    assert not p.returncode and p.stdout==b'-1\n0\n',p
    for field in (b"'nodes.length': 2",b"'merged.length': 0"):
        assert field in p.stderr,p
    print('PASS before-move source and destination length inspection')
    # Compose a swapped origin map twice. Repeated origins alone cannot expose a permutation bug.
    dual=source.replace('FileResource giving','FileResource and next of type borrowed FileResource giving')
    provider.write_text(dual.replace('primary as first','primary as next'))
    run('borrow-export',provider,d/'swap')
    run('borrow-compose',d/'swap',d/'swap',d/'identity')
    assert (d/'identity').read_bytes()==(d/'second').read_bytes()
    corrupt=bytearray((d/'swap').read_bytes())
    corrupt[140]^=1
    (d/'invalid').write_bytes(corrupt)
    run('borrow-compose',d/'invalid',d/'swap',d/'never',bad=True)
    assert not (d/'never').exists()
    print('PASS transitive permutation and damaged contract rejection')
    tree=(r/'tree.idiom').read_text()
    for text in [tree.replace('into merged','into nodes'),tree.replace('move merged','move nodes'),
                 tree.replace('all moving','all'),tree.replace('move merged','move absent')]:
        provider.write_text(text)
        run('check',provider,bad=True)
    # Both lists contain nodes. The last child must come from the transferred source.
    provider.write_text(tree.replace('            append all moving nodes into merged',
        '''            create prefix of type FileResource set to read resource open at "/dev/null"
            create mutable blank of type list of FileTree set to empty list of FileTree
            create head of type FileTree set to build FileTree providing
                document as move prefix
                branches as move blank
            append move head into merged
            append all moving nodes into merged''').replace('index number of arguments minus 1','index 1'))
    assert run('run',provider,'--','/dev/zero')==b'-1\n0\n'
    print('PASS ordered nonempty merge, alias, repeated move and malformed operation rejection')
