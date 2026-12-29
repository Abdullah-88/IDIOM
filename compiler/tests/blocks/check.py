"""Build canonical blocks and reject obsolete headers and omitted types."""
import os, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'), IDIOM_STDLIB_DIR=str(root/'stdlib'))
branch="""module Branch contains
    routine main of type action implements
        create count of type integer set to number of arguments
        if count is 0 then
            show "empty"
        otherwise
            show count
"""
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'case.idiom'
    out=Path(tmp)/'case'
    def check(code, valid):
        src.write_text(code)
        out.unlink(missing_ok=True)
        p=subprocess.run([exe,'build',src,'-o',out],capture_output=True,timeout=40)
        assert (p.returncode==0 if valid else 0<p.returncode<128) and out.exists()==valid,(code,p.stderr)
    check(branch,True)
    assert subprocess.check_output([out])==b'empty\n'
    assert subprocess.check_output([out,'a'])==b'1\n'
    check(branch.replace('otherwise','otherwise then'),False)
    check(branch.replace(' of type integer',''),False)
    for name,new,old in [
        ('r61/matrix','otherwise','otherwise then'),
        ('r50/cell-fixtures/scalar','resources','resource scope executes'),
        ('r60/text','tasks','task scope executes'),
        ('r64/graph','        graph\n','        task graph executes\n'),
        ('r64/lists','graph of list of integer','task graph of list of integer executes'),
        ('r67/text','graph of string','task graph of string executes'),
        ('r67/text','graph of string','graph'),
        ('r50/cell-fixtures/scalar','owner of type resource Meter','owner'),
        ('r68/records','graph of Message','task graph of Message executes'),
        ('r60/text','writer of type task handle','writer'),
        ('r60/text','messages of type channel of string','messages')]:
        code=(root/'tests'/(name+'.idiom')).read_text()
        assert new in code
        check(code,True)
        expected={'r64/graph':b'42\n','r64/lists':b'[0]\n','r67/text':b'first\nsecond\n','r61/matrix':b'42\n'}
        if name in expected:
            assert subprocess.check_output([out],timeout=10)==expected[name]
        check(code.replace(new,old,1),False)
        print('PASS',name,new.strip())
