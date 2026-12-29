import sys, tempfile, subprocess as sp, shutil
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp)
    app=base/'app'
    lib=base/'lib'
    app.mkdir()
    lib.mkdir()
    src=root/'examples/r70/generic'
    entry=app/'main.idiom'
    shutil.copy(src/entry.name,entry)
    shutil.copy(src/'Values.idiom',lib)
    cmd=[sys.argv[1],'roots']
    for mode in ('check','lint','build'):
        call=cmd+[mode,entry,app,lib]
        if mode=='build':call.extend(['-o',base/'program'])
        sp.run(call,check=True)
    assert sp.check_output([base/'program'])==b'42\n'
    assert sp.run(call,capture_output=True).returncode
    assert sp.check_output(cmd+['run',entry,app,lib,'--','first'])==b'42\n'
    shutil.copy(lib/'Values.idiom',app)
    assert b'ambiguous import' in sp.run(cmd+['check',entry,app,lib],capture_output=True).stderr
    print('PASS two-directory native check, lint, build, duplicate rejection and output preservation')
