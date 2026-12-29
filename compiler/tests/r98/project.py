from pathlib import Path
import tempfile,sys,subprocess as sp,shutil
root=Path(__file__).resolve().parents[2]
exe=sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ('app','lib'):(d/name).mkdir()
    for name,f in [('app','main.idiom'),('lib','Values.idiom')]:shutil.copy(root/'examples/r70/generic'/f,d/name)
    m=d/'main.workspace'
    m.write_text('entry app/main.idiom\nroot app\ndependency values.workspace at version 1.2.3\n')
    dep=d/'values.workspace'
    dep.write_text('version 1.2.3\nroot lib\n')
    assert sp.check_output([exe,'workspace','run',m])==b'42\n'
    for version in ('1.2.4','bad','1..3',''):
        dep.write_text('version '+version+'\nroot lib\n')
        assert sp.run([exe,'workspace','check',m],capture_output=True).returncode>0
    print('PASS exact version and invalid or mismatched dependencies')
    p=sp.run([sys.executable,root/'tools/step-r98.py',exe,root/'examples/r98/tree.idiom','/dev/null','/dev/zero'],input=b'break 32\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=45)
    assert not p.returncode and b"'root.archived': True" in p.stderr and b"'root.tag': 2" in p.stderr,p
    print('PASS mixed metadata debugger display')
