"""Parent identity after failure, recovery-arm publication and invalid targets."""
from pathlib import Path
import tempfile,sys,subprocess as sp
src=(Path(__file__).resolve().parents[2]/'examples/r83/promote.idiom').read_text()
move='                set stable to move replacement\n'
show='                perform inspectFile taking stable\n'
acquire='                create replacement of type FileResource set to read resource open at "/dev/null"\n'
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'test.idiom'
    target=f.with_suffix('.c')
    def check(s,expected=None):
        f.write_text(s)
        if expected is None:
            target.write_bytes(b'original')
            p=sp.run([sys.argv[1],'emit','--ownership-required',f,target],capture_output=True,timeout=15)
            assert p.returncode==2 and target.read_bytes()==b'original',(s,p)
        else:
            p=sp.run([sys.argv[1],'run',f],capture_output=True,timeout=25)
            assert not p.returncode and p.stdout==expected,(s,p)
    check(src.replace(move,move+move))
    check(src.replace(move,move+'                show "late"\n'))
    check(src.replace(move,move.replace('move replacement','move stable')))
    check(src.replace(acquire,acquire+'                show read resource close at replacement\n'))
    check(src.replace(acquire,acquire+'                create view of type borrowed FileResource set to replacement\n'))
    check(src.replace(move,acquire.replace('replacement','missing').replace('/dev/null','/dev/null/missing')+move),b'0\n0\n')
    handler=src.replace(acquire+move,acquire.replace('replacement','primary')).replace(show,acquire+move)
    check(handler,b'0\n')
    check(handler.replace('"/dev/null"','"/dev/null/missing"',1),b'-1\n')
    print('PASS five invalid promotions, rollback after acquisition and both recovery-arm paths')
