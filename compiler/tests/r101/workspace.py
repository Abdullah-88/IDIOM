from pathlib import Path
import tempfile,sys,subprocess as sp,shutil,json
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for folder,unit in [('app','main.idiom'),('lib','Values.idiom')]:
        (d/folder).mkdir()
        shutil.copy(root/'examples/r70/generic'/unit,d/folder)
    (d/'deps').mkdir()
    manifest=d/'main.workspace'
    manifest.write_text('entry app/main.idiom\nroot app\ndependency deps/values at version [1.9.0,2.0.0)\n')
    dep=d/'deps/values'
    dep.write_text('version 1.10.0\nroot ../lib\n')
    lock=d/'project.lock'
    def call(mode,*opts,fail=False):
        p=sp.run([sys.executable,root/'tools/workspace101.py',sys.argv[1],mode,manifest,lock,*opts],capture_output=True,timeout=45)
        assert (p.returncode>0 if fail else p.returncode==0),p
        return p.stdout
    call('lock')
    assert len(json.loads(lock.read_text())['files'])==4
    call('lock',fail=True)
    assert call('run')==b'42\n'
    call('build','-o',d/'exe')
    assert sp.check_output([d/'exe'])==b'42\n'
    for f in [dep,d/'lib/Values.idiom',manifest]:
        original=f.read_bytes()
        f.write_bytes(original+b'\n')
        call('build','-o',d/'unused',fail=True)
        assert not (d/'unused').exists()
        f.write_bytes(original)
    (d/'lib/new.idiom').write_text('module Extra contains\n')
    call('check',fail=True)
    print('PASS native workspace lock, version range, source drift, manifest drift, added source refusal and verified build')
