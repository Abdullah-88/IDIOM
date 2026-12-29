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
    cmd=[sys.argv[1],'workspace']
    manifest=base/'example.workspace'
    manifest.write_text('entry app/main.idiom\nroot app\nroot lib\n')
    for mode in ('check','lint','build'):
        call=cmd+[mode,manifest]
        if mode=='build':call.extend(['-o',base/'program'])
        sp.run(call,check=True)
    assert sp.check_output([base/'program'])==b'42\n'
    assert sp.run(call,capture_output=True).returncode
    assert sp.check_output(cmd+['run',manifest,'--','first'])==b'42\n'
    shutil.copy(lib/'Values.idiom',app)
    assert b'ambiguous import' in sp.run(cmd+['check',manifest],capture_output=True).stderr
    print('PASS two-directory native check, lint, build, duplicate rejection and output preservation')
    for content in ['entry app/main.idiom\n','entry /absolute\nroot app\n','root app\nentry app/main.idiom\n','entry app/main.idiom\nroot lib\n','entry app/main.idiom\nroot app\0bad']:
        manifest.write_text(content)
        assert sp.run(cmd+['check',manifest],capture_output=True).returncode>0
    print('PASS missing entry, invalid order, absolute and embedded NUL paths')
    (app/'Values.idiom').unlink()
    sub=base/'workspace'
    sub.mkdir()
    shared=sub/'shared'
    shared.write_text('root ../lib\n')
    for unit in ('left','right'):
        (sub/unit).mkdir()
        (sub/(unit+'.dep')).write_text('root '+unit+'\ndependency shared\n')
    manifest.write_text('entry app/main.idiom\nroot app\ndependency workspace/left.dep\ndependency workspace/right.dep\n')
    assert sp.check_output(cmd+['run',manifest])==b'42\n'
    shared.write_text('root ../lib\ndependency left.dep\n')
    assert b'cyclic' in sp.run(cmd+['check',manifest],capture_output=True).stderr
    print('PASS relative diamond workspace and dependency cycle rejection')
