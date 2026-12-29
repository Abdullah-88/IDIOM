"""R93 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r93'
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
    for name,expected in [('dispose','2\nBB\n0\n0\n3\nAAA\n0\n-1\n66\n2\nBB\n0\n'),('difference','1\n2\n1\n2\n'),('range','parent\n1\n1\n0\n1\n0\nparent\n1\n1\n0\nparent\n2\n1\n0\nparent\n1\n1\n0\n')]:
        got=run('run',src/(name+'.idiom'),'--','1','2')
        assert got==expected,(name,got)
        print('PASS',name)
    tree=src/'tree.idiom'
    assert run('run',tree,'--','/dev/zero','/dev/null')=='-1\n-1\n'
    assert run('run',tree,'--','/dev/null','/dev/zero')=='-1\n0\n'
    assert run('run',tree)=='-1\nfailed\n'
    print('PASS dynamic tree projection and empty tree recovery')
    import shutil
    provider=d/'provider.idiom'
    shutil.copy(src/'provider.idiom',provider)
    contract=d/'pair.json'
    contract.write_bytes(sp.check_output([sys.executable,root/'tools/contracts93.py',provider]))
    provider.unlink()
    client=d/'client.idiom'
    shutil.copy(src/'client.idiom',client)
    cmd=[sys.executable,root/'tools/project-r93.py',exe,'run',client,d,'--contract',contract]
    assert sp.check_output(cmd)==b'-1\n-1\n'
    data=json.loads(contract.read_text())
    for invalid in (1,-1,True,0.0,'0'):
        data['fields'][1][1]=invalid
        contract.write_text(json.dumps(data))
        assert sp.run(cmd,capture_output=True).returncode==2
    print('PASS standalone borrowed record constructor and five invalid origin contracts')
    p=sp.run([sys.executable,root/'tools/step-r93.py',exe,tree,'/dev/null','/dev/zero'],input=b'locals\nstep\nlocals\ncontinue\n',capture_output=True,timeout=40)
    assert p.returncode==0 and b"'position': 0" in p.stderr and b"'position': 1" in p.stderr and p.stdout==b'-1\n0\n',p
    print('PASS live source iterator on both iterations')
