"""Race a cold cache, then test dependency pins and binary-only consumption."""
from pathlib import Path
import subprocess as sp,tempfile,sys,os,concurrent.futures,shutil
root=Path(__file__).resolve().parents[2]
providers=root/'examples/r75/providers'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],timeout=90,capture_output=True,text=True)
    assert p.returncode==(3 if fail else 0),(args,p.returncode,p.stderr)
    return p.stdout.strip()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);store=d/'provider';cache=d/'cache'
    store.mkdir();cache.mkdir()
    for name,deps in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        unit=(root/'examples/r77' if name=='observe' else providers)/(name+'.idiom')
        run('resource-template',unit,store,name,*deps)
    args=['resource-specialize',store,cache,'observe']
    bindings=['identity:T=FileResource','relay:T=FileResource','observe:Owned=FileResource,Witness=FileResource']
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda specs:run(*args,*specs),[bindings,bindings[::-1]]))
    assert results[0]==results[1]
    directory=Path(results[0])
    assert list(cache.iterdir())==[directory]
    assert len(list(directory.glob('*.o')))==3 and len(list(directory.glob('*.r60')))==3
    assert not list(directory.glob('*.idiom')) and not list(directory.glob('*.idt'))
    for target in ['specialization.pin','relay.r60','identity.o']:
        p=directory/target
        saved=p.read_bytes()
        p.write_bytes(saved[:-1]+bytes([saved[-1]^1]))
        run(*args,*bindings,fail=True)
        p.write_bytes(saved)
    run(*args,*bindings[:-1],fail=True)
    run(*args,*bindings,bindings[1],fail=True)
    assert list(cache.iterdir())==[directory]
    shutil.rmtree(store)
    run('resource-link',providers/'client.idiom',directory,d/'program','observe')
    assert sp.check_output([d/'program'],timeout=5)==b'0\n-1\n0\n0\n'
    print('PASS concurrent publication, three corruption tests, invalid bindings, transitive binary-only link')
