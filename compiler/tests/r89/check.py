"""R89 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r89'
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
    record=src/'return.idiom'
    assert run('run',record)=='-1\n0\n'
    reject(record.read_text().replace('secondary as first','secondary as local'))
    reject(record.read_text().replace('and rightFile','and absentFile'))
    f=src/'nested.idiom'
    assert run('run',f)=='-1\n67\n'
    unit.write_text(f.read_text().replace('create fresh','create missing of type FileResource set to read resource open at "/dev/null/missing"\n                    create fresh'))
    assert run('run',unit)=='0\n-1\n66\n'
    reject(f.read_text().replace('move replacement','move alternate'))
    assert run('run',src/'next.idiom','--','0','two')=='1\n2\n1\n2\n'
    s=(src/'cancel.idiom').read_text()
    for line in ('await exchange on fast','start exchange on slow sending hex argument at index 0 receiving 4 bytes within 5000 milliseconds'):
        reject(s.replace(line,line+'\n            '+line))
    reject(s.replace('cancel stream slow','close stream slow'))
print('PASS R89 compiler')
