"""Multi-input projections and graph scheduling."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r78'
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
    f=src/'select.idiom'
    assert run('run',f)=='0\n0\n'
    s=f.read_text()
    for a,b in [('close at leftFile','close at rightFile'),('leftFile and rightFile','leftFile and leftFile'),
                ('give back second','give back absent'),('first of type borrowed','first of type'),
                ('leftFile and rightFile','leftFile'),('leftFile and rightFile','absent and rightFile'),
                ('give back second','give back first')]:
        assert a in s
        reject(s.replace(a,b))
    unit.write_text(s.replace('give back second','give back first').replace('close at leftFile','close at rightFile').replace('/dev/null','/dev/zero'))
    assert run('run',unit)=='0\n0\n'
    print('PASS first and second origins and seven invalid calls or lifetimes')
    bundle=d/'debug'
    run('debug','--build',f,bundle)
    lines=run('debug','--source',bundle)
    assert 'source.idiom:10 ' in lines and 'source.idiom:8 ' not in lines,lines
    print('PASS executable source mapping')
    f=root/'examples/r76/locks.idiom'
    run('semantic','--resource-cfg-check',f,out)
    assert [int(x['dependencies'],16) for x in json.loads(out.read_text())['graph_nodes']]==[0,0,3,4]
    reject(f.read_text().replace('indexData and entries','indexData and entries after update'))
    print('PASS read sharing, writer barriers, implicit/explicit cycle refusal')
    f=src/'records.idiom'
    assert run('run',f)=='ready\nfalse\n0\n1\nready\nfalse\n0\n10\nready\nfalse\n0\n100\n'
    reject(f.read_text().replace('set to initial','set to note'))
    reject(f.read_text().replace('set to initial','set to available'))
    print('PASS named boolean snapshots and wrong-type or recursive initializers')
    f=src/'async.idiom'
    s=f.read_text()
    assert run('run',f)=='completed\n'
    run('semantic','--resource-cfg-check',f,out)
    assert json.loads(out.read_text())['transitions']=='DAPBdApB'
    run('emit','--ownership-required',f,out)
    for old,new,result in [('/bin/true','/bin/false','failed'),('/bin/true','/dev/null/absent','failed'),('await ','cancel ','completed')]:
        unit.write_text(s.replace(old,new))
        assert run('run',unit)==result+'\n'
    for old,new in [('await process child','await resolution lookup'),('await resolution lookup','cancel process lookup'),
                    ('await process child',''),('await process child','await process missing'),
                    ('port 80','port 65536'),('create child','create lookup'),(' of type ProcessHandle',''),
                    ('/bin/true','/bin/true;false'),('await process child','await process child\n            cancel process child')]:
        reject(s.replace(old,new))
    print('PASS async completion, cancellation, process failure, exceptional cleanup and nine refusals')
    store=d/'store'
    store.mkdir()
    providers=root/'examples/r75/providers'
    run('resource-pack',providers/'identity.idiom',store,'identity','--type=T=FileResource')
    run('resource-pack',providers/'relay.idiom',store,'relay','--type=T=FileResource','identity')
    unit.write_text((root/'examples/r77/observe.idiom').read_text())
    for spec in ('Owned=FileResource','Owned=FileResource,Owned=FileResource','Wrong=FileResource,Witness=FileResource','Owned=FileResource,Witness=FileResource,'):
        run('resource-pack',unit,store,'observe','--type='+spec,'relay',fail=True)
    run('resource-pack',unit,store,'observe','--type=Witness=FileResource,Owned=FileResource','relay')
    unit.unlink()
    run('resource-link',providers/'client.idiom',store,d/'client','observe')
    assert sp.check_output([d/'client'],timeout=5)==b'0\n-1\n0\n0\n'
    print('PASS explicit out-of-order type bindings and transitive link without provider source')
    lines=(src/'async.idiom').read_text().splitlines()
    def many(n):
        return '\n'.join(lines[:3]+[lines[3].replace('lookup',f'request{i}') for i in range(n)]+[f'            cancel resolution request{i}' for i in range(n)]+lines[7:])+'\n'
    unit.write_text(many(32))
    run('semantic','--resource-cfg-check',unit,out)
    trace=json.loads(out.read_text())['transitions']
    assert trace==''.join(op+chr(65+i) for op in 'Dd' for i in range(32))
    reject(many(33))
    print('PASS 32-slot proof encoding and overflow rejection')
    unit.write_text((src/'inspect.idiom').read_text())
    run('resource-pack',unit,store,'inspect','--type=Number=integer,Owned=FileResource')
    unit.unlink()
    run('resource-link',src/'client.idiom',store,d/'mixed','inspect')
    assert sp.check_output([d/'mixed'],timeout=5)==b'42\n-1\n0\n'
    print('PASS reverse-order integer and FileResource specialization')
