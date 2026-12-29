"""Both arms publish independently. Each following attempt sees current identities."""
from pathlib import Path
import sys,tempfile,subprocess as sp
root=Path(__file__).resolve().parents[2]
src=(root/'examples/r84/group.idiom').read_text()
prefix,rest=src.split('            attempt\n',1)
yes,rest=rest.split('            recover taking innerFailure',1)
rest=rest.split('                perform inspectFile taking stable\n',1)[1]
no=yes.replace('replacement','rescue').replace('alternate','spare').replace('/dev/null','/dev/zero')
def arm(main,recovery,name):
    return '            attempt\n'+main+f'            recover taking {name} of type FileResourceFailure then\n'+recovery
def fail(s):return s.replace('/dev/zero','/dev/null/missing',1)
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'arms.idiom'
    for program,expected in [
        (arm(yes,no,'firstFailure'),'-1\n0\n'),
        (arm(fail(yes),no,'firstFailure'),'0\n0\n'),
        (arm(fail(yes),fail(no),'firstFailure'),'outer\n'),
        (arm(yes,no,'firstFailure')+arm(fail(yes),no,'secondFailure'),'0\n0\n'),
        (arm(yes,no,'firstFailure')+arm(fail(yes),'                perform inspectFile taking stable\n','secondFailure'),'-1\n-1\n0\n')
    ]:
        f.write_text(prefix+program+rest)
        p=sp.run([sys.argv[1],'run',f],text=True,capture_output=True,timeout=25)
        assert p.returncode==0 and p.stdout==expected,(p,f.read_text())
    print('PASS five success, recovery, secondary failure and sequential publication paths')
