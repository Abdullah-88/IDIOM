"""R88 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r88'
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
    f=src/'views.idiom'
    assert run('run',f)=='0\n-1\n'
    for old,new in [('primary as','secondary as'),('secondary from','missing from'),('secondary from pair','secondary from elsewhere'),('create selected','show read resource close at rightFile\n            create selected')]:
        reject(f.read_text().replace(old,new))
    print('PASS borrowed record projection and owner lifetime')
    s=(src/'concat.idiom').read_text()
    assert run('run',src/'concat.idiom','--','leaf').startswith('parent\n1\nleaf\n0\nleaf\n')
    reject(s.replace('index 1 in childrenCopy','index 2 in childrenCopy'))
    print('PASS recursive managed list concatenation')
    out.unlink(missing_ok=True)
    run('build',src/'modulo.idiom','-o',out)
    for x in ['1','3','999999999999999999','0','2','bad','-1','1234567890123456789']:
        p=sp.run([out,x,'y'],capture_output=True,timeout=5)
        if x in ('1','3','999999999999999999'):assert p.stdout==b'1\n2\n1\n2\n' and not p.returncode
        else:assert p.returncode and not p.stdout
    print('PASS modulo lookup and physical alias rejection')
