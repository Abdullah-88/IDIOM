"""Source-level mixed file and buffer replacement, with rollback and rejection tests."""
from pathlib import Path
import os,sys,tempfile,subprocess as sp
root=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
src=(root/'examples/r88/mixed.idiom').read_text()
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    f=d/'test.idiom'
    unit=d/'unit.c'
    def test(text,expected):
        f.write_text(text)
        unit.unlink(missing_ok=True)
        sp.run([exe,'emit','--ownership-required',f,unit],check=True,timeout=45)
        assert 'idiom_rabi_replace_group(' in unit.read_text()
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',unit,'-lm','-o',d/'unit'],check=True,timeout=90)
        for _ in range(5):
            p=sp.run([d/'unit'],timeout=5,capture_output=True,env=env)
            assert not p.returncode and not p.stderr and p.stdout==expected,(p.stderr[:200],p.stdout)
    test(src,b'-1\n66\n')
    lines=src.splitlines()
    lines[6],lines[7]=lines[7],lines[6]
    failed=('\n'.join(lines)+'\n').replace('/dev/null','/dev/null/missing')
    test(failed,b'0\n0\n65\n')
    test(src.replace('containing "B"','containing ""'),b'-1\n-1\n')
    for bad in [src.replace('move replacement','move alternate').replace('move alternate\n            recover','move replacement\n            recover'),src.replace('buffer containing "B"','buffer containing 10'),src.replace('move alternate','move replacement')]:
        f.write_text(bad)
        unit.write_bytes(b'intact')
        p=sp.run([exe,'emit','--ownership-required',f,unit],capture_output=True,timeout=15)
        assert p.returncode==2 and unit.read_bytes()==b'intact',p
    print('PASS',cc,'mixed publication, buffer rollback after failed open, empty buffer, wrong family and duplicate move')
