"""R83 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r83'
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
    f=src/'storage.idiom'
    assert run('run',f)=='1\n2\n'*2
    run('semantic','--resource-cfg-check',f,out)
    proof=json.loads(out.read_text())
    assert all(int(n['dependencies'],16)==0 for n in proof['graph_nodes'])
    for a,b in [('index 1','index 2'),('first and second','original and second'),('index 0','index -1'),('borrowed mutex set','mutex set')]:
        reject(f.read_text().replace(a,b))
    bundle=d/'dbg'
    run('debug','--build',f,bundle)
    rows=run('debug','--breakpoints',bundle).splitlines()
    assert rows and len(set(rows))==len(rows) and all(x.startswith('break source.idiom:') for x in rows)
    print('PASS independent critical sections, moved owner and index refusals, unique GDB breakpoints')
    f=src/'issues.idiom'
    assert run('run',f,'--','x')=='stop\n'
    reject(f.read_text().replace('raise PublishFailure','raise OtherFailure'))
    reject(f.read_text().replace('message of type string','message of type integer'))
    f=src/'promote.idiom'
    assert run('run',f)=='-1\n'
    unit.write_text(f.read_text().replace('/dev/null','/dev/null/missing'))
    assert run('run',unit)=='0\n0\n'
    reject(f.read_text().replace('mutable stable','stable'))
    reject(f.read_text().replace('set stable','set missing'))
    f=src/'timeout.idiom'
    assert run('run',f)=='process I/O timeout\n'
    reject(f.read_text().replace('25 milliseconds','0 milliseconds'))
    print('PASS checked custom worker issue, owner replacement, failed open rollback, timeout')
    lib=d/'lib'
    lib.mkdir()
    for name,dep in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        p=root/'examples'/('r77' if name=='observe' else 'r75/providers')/(name+'.idiom')
        unit.write_bytes(p.read_bytes())
        run('resource-binary-template',unit,lib,name,*dep)
        unit.unlink()
    assert not any(b'inspection' in p.read_bytes() for p in lib.rglob('*') if p.is_file())
    run('resource-instantiate',root/'examples/r75/providers/client.idiom',lib,d/'client','observe','observe:Owned=FileResource,Witness=FileResource','relay:T=FileResource','identity:T=FileResource')
    assert sp.check_output([d/'client'],timeout=10)==b'0\n-1\n0\n0\n'
    print('PASS mixed binary template with deleted provider inputs and transitive dependencies')
