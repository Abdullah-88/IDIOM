"""Native ownership parity and R73 acceptance tests."""
import os,sys,subprocess as sp,tempfile,itertools
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
prior=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args):
    p=sp.run(args,capture_output=True,timeout=90)
    assert p.returncode==0,(args,p.stderr[:400])
    return p.stdout
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'sample.idiom'
    out=Path(d)/'out.c'
    def accepts(source,compiler=exe):
        f.write_text(source)
        out.write_text('old')
        p=sp.run([compiler,'emit',f,out],capture_output=True,timeout=25)
        assert p.returncode in (0,2) and (out.read_text()=='old')==(p.returncode==2),(p.returncode,p.stderr)
        return not p.returncode
    base=(root/'examples/r70/cancellation.idiom').read_text().split('            cancel task worker')[0]
    cases=0
    for n in range(1,4):
        for actions in itertools.product(['cancel task worker','join task worker','close channel messages','join task unknown'],repeat=n):
            source=base+''.join('            '+line+'\n' for line in actions)
            valid=accepts(source)
            if prior:assert valid==accepts(source,prior),actions
            assert valid==(actions in [('cancel task worker',),('cancel task worker','join task worker'),('cancel task worker','join task worker','close channel messages')]),(actions,valid)
            cases+=1
    print('PASS',cases,'task sequences',flush=True)
    for name,want in [('tests/e6_r14_alias_composition/recovery','7'),('tests/e6_r14_alias_composition/shared_field','3'),('tests/r61/matrix','42'),('examples/r73/registry','2 1 Ada 1'),('examples/r73/locks','0 0')]:
        assert run(exe,'run',root/(name+'.idiom')).decode().split()==want.split(),name
    locks=(root/'examples/r73/locks.idiom').read_text()
    assert not accepts(locks.replace('ledger and output','ledger and ledger'))
    assert not accepts(locks.replace('ledger and output','ledger and output after lastJob'))
    matrix=(root/'tests/r61/matrix.idiom').read_text()
    assert not accepts(matrix.replace('                otherwise\n                    show 0\n',''))
    assert not accepts(matrix.replace('amount of type integer','amount of type boolean'))
    field=(root/'tests/e6_r14_alias_composition/shared_field.idiom').read_text()
    assert not accepts(field.replace('show first_value from pair_value','show child_loan'))
    assert not accepts(field.replace('verify child_loan is 3','set child_loan to 5'))
    registry=(root/'examples/r73/registry.idiom').read_text()
    assert not accepts(registry.replace('taking names and 7','taking names and "7"'))
    assert not accepts(registry.replace('putValueInt of type string taking','putValueInt taking'))
    print('PASS nested matching, aliases, lock sets and generic maps')
