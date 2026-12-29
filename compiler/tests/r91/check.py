"""R91 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r91'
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
    for name,expected in [('family','0\n-1\n66\n'),('loans','-1\n0\n0\n'),('indices','1\n2\n1\n2\n')]:
        assert run('run',src/(name+'.idiom'),'--','0','1')==expected
    assert run('run',src/'trees.idiom','--','leaf')==run('run',root/'examples/r87/nested.idiom','--','leaf')
    for name,a,b in [('family','alternate of type Ledger','alternate of type Journal'),('family','resource Journal','resource Ledger'),('loans','secondary from reversed','secondary from missing'),('indices','index 1 modulo','index 64 modulo'),('trees','taking 1 items','taking 2 items'),('bytes','middle joined with reply','middle joined with absent'),('bytes','of type ByteBuffer set to slice','set to slice')]:
        s=(src/(name+'.idiom')).read_text()
        assert a in s
        reject(s.replace(a,b))
print('PASS families, repeated borrow origins, dynamic mutex sum, nested slices and seven negative checks')
