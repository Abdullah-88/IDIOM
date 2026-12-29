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
    assert json.loads(call('status'))['clean']
    call('verify')
    (d/'lib/extra.idiom').write_text('module Extra contains\n')
    (d/'lib/Values.idiom').unlink()
    dep.write_text('version 1.11.0\nroot ../lib\n')
    assert json.loads(call('status',fail=True))==dict(added=['lib/extra.idiom'],removed=['lib/Values.idiom'],modified=['deps/values'],clean=False)
    call('verify',fail=True)
    print('PASS workspace verify and exact added, removed and modified dependency paths')
