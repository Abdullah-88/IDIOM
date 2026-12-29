import os,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    p=subprocess.run(args,capture_output=True,timeout=40)
    if p.returncode!=status:
        raise RuntimeError((args,p.returncode,p.stderr[:600]))
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'unit.idiom'
    template=d/'mixed.gt'
    tool=root/'tools/resource-template.py'
    src.write_bytes((root/'tests/r66/mixed.idiom').read_bytes())
    run(sys.executable,tool,'export',src,template)
    src.unlink()
    run(sys.executable,tool,'specialize',exe,template,d,'FileResource')
    run(exe,'resource-link',root/'tests/r65/client.idiom',d,d/'client','mixed')
    assert run(d/'client')==b'0\n42\n0\n-1\n0\n0\n0\n'
    print('PASS mixed template consumer')
    template.write_bytes(template.read_bytes()+b'x')
    run(sys.executable,tool,'specialize',exe,template,d,'FileResource',status=1)
    print('PASS corrupt envelope rejected')
    graph=(root/'tests/r64/graph.idiom').read_text()
    src.write_text(graph.replace('at least 1','at most 2',1).replace('at least 1','is 1'))
    for n,want in enumerate([b'42\n42\n',b'42\n42\n1\n',b'42\n42\n',b'42\n']):
        assert run(exe,'run',src,'--',*(['x']*n))==want
        print('PASS graph argc',n)
    for op in ['is 3','at least 2','is -1','is 0000000']:
        src.write_text(graph.replace('at least 1','at most 2',1).replace('at least 1',op))
        out=d/'result.c'
        out.write_bytes(b'keep')
        run(exe,'emit',src,out,status=2)
        assert out.read_bytes()==b'keep'
        print('PASS reject',op)
    import json,runpy
    verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
    src.write_text((root/'tests/r65/observe.idiom').read_text()+
                   (root/'tests/r65/server.idiom').read_text().split('\n',1)[1])
    run(exe,'semantic','--ownership-required',src,d/'tcp.json')
    plan=json.loads((d/'tcp.json').read_text())
    verify(plan)
    print('PASS family replay')
    plan['typed_decisions'][0]['type']='TcpResource'
    try:verify(plan)
    except ValueError as error:assert str(error)=='argument family mismatch'
    else:raise AssertionError('accepted altered family')
    print('PASS reject family mismatch')
    for family in ('TcpResource','TcpListener'):
        store=d/family
        store.mkdir()
        source=(root/'tests/r65/observe.idiom').read_text()
        src.write_text(source.replace('action taking','action generic over T taking')
                       .replace('borrowed '+family,'borrowed T'))
        blob=store/'observer.gt'
        run(sys.executable,tool,'export',src,blob)
        src.unlink()
        run(sys.executable,tool,'specialize',exe,blob,store,family)
        assert (store/'observe.r60').read_text().splitlines()[0].split()[-1]=='ATCF'
        run(exe,'resource-link',root/'tests/r65/server.idiom',store,store/'server','observe')
        print('PASS generic borrowed',family)
