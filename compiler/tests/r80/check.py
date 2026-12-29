"""R80 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r80'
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
    f=src/'mutex.idiom'
    run('semantic','--resource-cfg-check',f,out)
    graph=json.loads(out.read_text())
    assert [m['identity'] for m in graph['mutex_bindings']]==[-1,0,0,3,4]
    assert [int(node['dependencies'],16) for node in graph['graph_nodes']]==[0,0,3,3]
    assert run('run',f)=='0\n'*4
    for old,new in [('delta under lock moved','delta under lock gate'),('move gate','move unknown'),('lock moved','lock moved and indexData'),('under lock entries','under lock missing'),('create entries','create moved'),('new mutex\n            start','move moved\n            start')]:
        assert old in f.read_text()
        reject(f.read_text().replace(old,new))
    print('PASS mutex creation, moves, aliases, duplicate acquisition and invalid states')
    f=src/'conditional.idiom'
    assert run('run',f)=='0\n'
    assert run('run',f,'--','x')=='-1\n'
    for owner in ['leftFile','rightFile']:
        reject(f.read_text().replace('show read resource byte',f'show read resource close at {owner}\n            show read resource byte'))
    reject(f.read_text().replace('give back second','give back absent'))
    reject(f.read_text().replace('otherwise','otherwise then'))
    print('PASS both conditional borrowed origins and invalid closures')
    f=src/'stream.idiom'
    assert run('run',f)=='missing process argument\n'
    assert run('run',f,'--','x y;$z')=='started\nreceived x y;$z\n'
    reject(f.read_text().replace('index 0','index many'))
    print('PASS dynamic process argv, missing argument recovery and stdout stream')
    store=d/'store';cache=d/'cache'
    store.mkdir();cache.mkdir()
    run('resource-template',src/'descend.idiom',store,'descend')
    args=['resource-specialize',store,cache,'descend']
    spec='descend:Count=integer,Owned=FileResource'
    path=Path(run(*args,spec).strip())
    assert {p.suffix for p in path.iterdir()}=={'.o','.r60','.pin'}
    stat=(path/'descend.o').stat()
    assert run(*args,spec).strip()==str(path)
    assert (path/'descend.o').stat().st_mtime_ns==stat.st_mtime_ns
    run(*args,'descend:Count=integer,Owned=integer',fail=True)
    run(*args,'descend:Count=FileResource,Owned=FileResource',fail=True)
    (store/'descend.idt').unlink()
    run('resource-link',src/'client.idiom',path,d/'exe','descend')
    assert sp.check_output([d/'exe'],timeout=5)==b'0\n'
    print('PASS recursive constrained template, explicit bindings, cache hit and binary-only link')
    f=src/'fields.idiom'
    assert run('run',f)=='before\ntrue\n1\nbefore\ntrue\n42\nbefore\ntrue\n1\n'
    s=f.read_text()
    reject(s.replace('sequence from current to 42','content from current to second'))
    reject(s.replace('sequence from current to 42','missing from current to second'))
    reject(s.replace('sequence from current to 42','content from current to saved'))
    reject(s.replace('set sequence from current to 42','set current to replacement'))
    print('PASS disjoint field mutation, snapshot preservation and overlapping loan refusal')
    bundle=d/'debug'
    run('debug','--build',src/'conditional.idiom',bundle)
    rows=run('debug','--source',bundle)
    assert rows.count('source.idiom:12 ')==2 and 'source.idiom:15 ' not in rows,rows
    assert 'source.idiom:3 ' in rows
    print('PASS both generated continuations resolve to the same original source line')
    for file,old,new,code in [('mutex','delta under lock moved','delta under lock gate','E6C-MUTEX001'),('stream','index 0','index bad','E5-ASYNC001')]:
        unit.write_text((src/(file+'.idiom')).read_text().replace(old,new))
        p=sp.run([exe,'emit',unit,out],capture_output=True,text=True)
        assert p.returncode==2 and code in p.stderr,p.stderr
    unit.write_text('module Demo contains\n    routine main of type action implements\n        show   "keep  spaces"\n')
    p=sp.run([exe,'lint',unit],capture_output=True,text=True)
    assert p.returncode==1 and p.stdout.count('R80-W003')==1,p
    assert 'show "keep  spaces"' in run('fmt',unit)
    print('PASS located diagnostic classes and quote-aware lint/format agreement')
    f=src/'handler.idiom'
    assert run('run',f)=='fallback\ndone\n'
    assert run('run',f,'--','localhost')=='resolved\ndone\n'
    run('semantic','--resource-cfg-check',f,out)
    assert [v['branch'] for v in json.loads(out.read_text())['scopes']]==['attempt','recover','attempt']
    reject(f.read_text().replace('            await process worker\n        attempt','        attempt'))
    reject(f.read_text().replace('await process worker','await resolution lookup'))
    print('PASS recovery-local process ownership, dynamic DNS, isolated names and balanced joins')
