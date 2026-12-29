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
    r=root/'examples/r97'
    assert run('run',r/'channel.idiom','--','leaf')==b'parent\n1\nleaf\n0\n'*2+b'leaf\n0\n'
    provider.write_bytes((r/'choose.idiom').read_bytes())
    run('resource-binary-template',provider,store,'observe')
    provider.unlink()
    run('resource-instantiate',r/'client.idiom',store,binary,'observe','observe:Owned=FileResource,Witness=FileResource')
    for args,val in [([],b'-1'),(['a','b','c'],b'-1'),(['a','b','c','d'],b'0'),(['a']*5,b'-1')]:
        got=sp.check_output([binary,*args])
        assert got==val+b'\n-1\n0\n0\n0\n',got
    print('PASS composed origins, bulk channel, reversed records and runtime generic selector')
    assert run('run',r/'guard.idiom').decode()=='2\n\n0\n0\n6\n界éA\n0\n-1\n66\n2\n\n0\n'
    tree=r/'tree.idiom'
    assert run('run',tree,'--','/dev/zero')==b'-1\n0\n0\n-1\n'
    assert run('run',tree,'--','/dev/zero','/dev/null/missing')==b'failed\n'
    for before,after in [('move fallback','move input'),('mirror as move backup','document as move backup'),('mirror from root','absent from root')]:
        provider.write_text(tree.read_text().replace(before,after))
        run('check',provider,bad=True)
    run('borrow-compose',contract,d/'second',d/'second',d/'second',d/'chain')
    assert (d/'chain').read_bytes()==contract.read_bytes()
    print('PASS chained contracts, multi-file nodes, duplicate move and projection checks')
    p=sp.run([sys.executable,root/'tools/step-r96.py',exe,tree,'/dev/zero'],input=b'break 26\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=40)
    assert not p.returncode and b"'root.mirror.live': 1" in p.stderr and b"'root.document.live': 1" in p.stderr,p
    print('PASS live resource fields at breakpoint')
    for width in (3,5,8,9):
        src=tree.read_text()
        for k in range(2,width):
            def add(anchor,more):
                global src
                src=src.replace(anchor,more+'\n'+anchor)
            add('        property mirror',f'        property owned{k} of type FileResource')
            for label,pad,key in [('leaf',16,'fallback'),('root',12,'backup')]:
                add(' '*pad+'create '+label,' '*pad+f'create value{k}{label} of type FileResource set to read resource open at "/dev/zero"')
                add(' '*(pad+4)+'mirror as move '+key,' '*(pad+4)+f'owned{k} as move value{k}{label}')
        provider.write_text(src.replace('mirror from root',f'owned{width-1} from root'))
        if width>8:run('check',provider,bad=True)
        else:assert run('run',provider,'--','/dev/zero')==b'-1\n0\n0\n-1\n'
    print('PASS recursive node widths 3, 5 and 8 with rejection at 9')
    for unit in ('pool','channel'):
        emitted=d/(unit+'.c')
        run('emit','--ownership-required',r/(unit+'.idiom'),emitted)
        code=emitted.read_text()
        assert 'publish96(' in code and 'take96(' in code and 'claim96(' in code and 'release96(' in code
    assert run('run',r/'pool.idiom','--','65535','1','65536')==b'1\n2\n1\n2\n'
    run('run',r/'pool.idiom','--','256','1','256',bad=True)
    print('PASS native graph queue and lock lease lowering, dynamic index alias rejection')
    run('borrow-export',r/'provider.idiom',d/'forwarded')
    assert (d/'forwarded').read_bytes()==contract.read_bytes()
    for old,new in [('set to first','set to forwarded'),('set to original','set to absent'),('primary as original','secondary as original')]:
        provider.write_text((r/'provider.idiom').read_text().replace(old,new))
        run('borrow-export',provider,d/'unused',bad=True)
        assert not (d/'unused').exists()
    assert run('run',r/'metadata.idiom','--','/dev/null','/dev/zero')==b'2\n1\n-1\n0\n0\n-1\n'
    for old,new in [('tag as position','tag as move input'),('tag as number of arguments','tag as position'),('show tag from root','show mirror from root')]:
        provider.write_text((r/'metadata.idiom').read_text().replace(old,new))
        run('check',provider,bad=True)
    print('PASS canonical alias contracts, recursive integer metadata, invalid origins and types')
    p=sp.run([sys.executable,root/'tools/step-r97.py',exe,r/'metadata.idiom','/dev/null','/dev/zero'],input=b'break 29\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=40)
    assert not p.returncode and b"'root.tag': 2" in p.stderr and b"'root.document.live': 1" in p.stderr,p
    print('PASS debugger metadata and live files')
