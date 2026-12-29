"""Exercise multi-level borrowed origins and the native project formatter."""
import tempfile,subprocess as sp,sys,os
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    (d/'idiom.toml').touch()
    (d/'src').mkdir()
    f=d/'src/main.idiom'
    old='module Hello contains\n    routine main of type action implements\n        show    "Hi"\n'
    f.write_text(old)
    p=sp.run([exe,'format','--diff'],cwd=d,capture_output=True,env=dict(os.environ,PATH='/nonexistent'),timeout=25)
    assert p.returncode==0 and b'+        show "Hi"' in p.stdout and f.read_text()==old,p
    sp.run(['patch','--silent',str(f)],cwd=d,input=p.stdout,check=True)
    assert f.read_text()==old.replace('show    ','show ')
    print('PASS native project diff, no PATH dependency and patch round trip')
    s=(root/'examples/r85/nested.idiom').read_text().replace('    routine inspectFile','''    routine borrowFile of type calculation taking stream of type borrowed FileResource giving back borrowed FileResource implements
        give back stream
    routine inspectFile''').replace('set to witness','set to borrowFile taking witness')
    f.write_text(s)
    assert sp.check_output([exe,'run',f],timeout=30)==b'0\n-1\n'
    f.write_text(s.replace('borrowFile taking witness','borrowFile taking stable'))
    out=d/'tmp.c';out.write_text('preserved')
    p=sp.run([exe,'emit','--ownership-required',f,out],timeout=20,capture_output=True)
    assert p.returncode==2 and out.read_text()=='preserved',p
    print('PASS returned loan underlying owner tracked through nested promotion')
