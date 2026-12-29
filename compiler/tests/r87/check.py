"""R87 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r87'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],text=True,timeout=45,capture_output=True)
    assert p.returncode in ((2,3) if fail else (0,)),(args,p.returncode,p.stderr[:300])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'bad.idiom'
    out=d/'output'
    def reject(s):
        unit.write_text(s)
        out.write_bytes(b'keep')
        for args in ([],['--ownership-required']):
            run('emit',*args,unit,out,fail=True)
            assert out.read_bytes()==b'keep'
    f=src/'runtime.idiom'
    run('build',f,'-o',out)
    for v in ['0','1','01','2','3','-1','x','',' 1','100','1x']:
        p=sp.run([out,v,'x','y'],capture_output=True,timeout=5)
        if v in ('1','01','2'):assert not p.returncode and p.stdout==b'1\n2\n1\n2\n',p
        else:assert p.returncode and not p.stdout,p
    print('PASS dynamic mutex lookup, alias rejection and invalid runtime indices')
    f=src/'returned.idiom'
    assert run('run',f)=='0\n0\n'
    reject(f.read_text().replace('close at leftFile','close at rightFile'))
    reject(f.read_text().replace('forwardView taking rightFile and leftFile','forwardView taking leftFile and rightFile'))
    print('PASS stored interprocedural reference, live origin and independent close')
    f=src/'nested.idiom'
    assert run('run',f,'--','one')=='parent\n1\none\n0\none\n0\nparent\n1\none\n0\nparent\n2\none\n0\nparent\n1\none\n0\n'
    reject(f.read_text().replace('index 0 in childrenCopy','index 1 in childrenCopy'))
    reject(f.read_text().replace('list of Node set to children','list of string set to children'))
    print('PASS nested recursive snapshot traversal and bounds')
    s=(src/'stream.idiom').read_text()
    for change in ['','close stream client\n            close stream client','cancel read client','await all requests within 50 milliseconds']:
        reject(s.replace('close stream client',change))
    reject(s.replace('await exchange on client','await exchange on missing'))
    reject(s.replace('of type TcpStream ',''))
    print('PASS rejected leaks, double-close, wrong-kind operations, missing names and missing stream type')
