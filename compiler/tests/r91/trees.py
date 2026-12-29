from pathlib import Path
import subprocess as sp,sys,tempfile
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'main.idiom'
    program=(root/'examples/r91/owned.idiom').read_text()
    base=[sys.executable,root/'tools/project-r91.py','--resource-trees',sys.argv[1]]
    def run(text,expected=None):
        unit.write_text(text)
        p=sp.run(base+['run' if expected else 'check',unit,tmp],capture_output=True,timeout=50)
        if expected:
            assert not p.returncode and p.stdout==expected,p
        else:
            assert p.returncode==2 and b'line ' in p.stderr,p
    run(program,b'-1\n0\n')
    run(program.replace('/dev/null','/dev/null/missing'),b'failed\n')
    for a,b in [('index 0','index 1'),('payload as move other','payload as move input'),
                ('payload from root','payload from leaf'),('children as move nodes','children as move emptyNodes'),
                ('append move leaf','append leaf'),('of type FileTree set to build','set to build')]:
        run(program.replace(a,b))
    print('PASS file tree projection, acquisition failure and six invalid tree operations')
