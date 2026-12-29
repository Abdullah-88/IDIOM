"""End-relative pool and static reference bounds on each installed compiler."""
from pathlib import Path
import sys,subprocess as sp,tempfile
src=Path(__file__).resolve().parents[2]/'examples/r86'
exe=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    output=d/'program'
    source=d/'main.idiom'
    def build(s):
        output.unlink(missing_ok=True)
        source.write_text(s)
        sp.run([exe,'build',source,'-o',output],timeout=60,check=True)
    def refuse(s):
        source.write_text(s)
        p=sp.run([exe,'emit','--ownership-required',source,d/'unit.c'],capture_output=True,timeout=20)
        assert p.returncode==2 and not (d/'unit.c').exists(),p
    code=(src/'indexed.idiom').read_text()
    build(code)
    for n in range(66):
        p=sp.run([output]+['x']*n,capture_output=True,timeout=5)
        if 2<=n<=64:assert not p.returncode and p.stdout==b'1\n2\n1\n2\n',(n,p)
        else:assert p.returncode and not p.stdout,(n,p)
    for bad in ['0','65','-1','true']:
        refuse(code.replace('minus 1','minus '+bad))
    print('PASS 66 runtime pool sizes and four invalid offsets')
    code=(src/'references.idiom').read_text()
    one='            append witness into refs\n'
    assert one in code
    for n in [1,2,8,32,64]:
        s=code.replace(one,one*n)
        build(s.replace('index 0','index '+str(n-1)))
        assert sp.check_output([output],timeout=5)==b'0\n-1\n'
        refuse(s.replace('index 0','index '+str(n)))
    refuse(code.replace(one,one*65))
    print('PASS stored reference positions and boundaries through 64 elements')
