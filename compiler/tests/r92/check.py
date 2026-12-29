"""R92 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r92'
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
    for name,expected in [('dispose','2\n0\n0\n3\n0\n-1\n66\n2\n0\n'),('shared','-1\n-1\n'),('product','1\n2\n1\n2\n'),('reverse','parent\n1\n1\n0\n1\n0\nparent\n1\n1\n0\nparent\n2\n1\n0\nparent\n1\n1\n0\n')]:
        assert run('run',src/(name+'.idiom'),'--','1','1')==expected
        print('PASS',name)
    tree=src/'tree.idiom'
    assert run('run',tree,'--','/dev/zero','/dev/null')=='-1\n0\n'
    assert run('run',tree,'--','/dev/zero','/dev/null/missing')=='failed\n'
    assert run('run',tree)=='-1\nfailed\n'
    reject(tree.read_text().replace('move leaf','move input'))
    reject((src/'dispose.idiom').read_text().replace('clear data','clear backup'))
    reject((src/'shared.idiom').read_text().replace('primary as first','primary as missing'))
    reject((src/'functions.idiom').read_text().replace('borrowed ByteBuffer','ByteBuffer'))
    print('PASS tree success, partial acquisition failure, empty projection and four malformed ownership cases')
