"""R90 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r90'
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
    for name,output in [('triple','-1\n0\n0\n'),('retry','0\n-1\n66\n'),('affine','1\n2\n1\n2\n')]:
        assert run('run',src/(name+'.idiom'),'--','0','two')==output
    for name,a,b in [('triple','secondary as third','secondary as first'),('triple','and extra','and unknown'),('affine','times 3','times xyz'),('retry','move replacement','move alternate'),('result','of type ByteBuffer ',' '),('result','show reply','show other'),('result','close stream fast','await exchange on fast')]:
        s=(src/(name+'.idiom')).read_text()
        assert a in s
        reject(s.replace(a,b))
print('PASS triple borrow, transactional retry, mutex arithmetic and seven rejections')
