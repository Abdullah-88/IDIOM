"""R85 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r85'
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
    f=src/'nested.idiom'
    nested=f.read_text()
    assert run('run',f)=='0\n-1\n'
    reject(nested.replace('set to witness','set to stable'))
    reject(nested.replace('set candidate to move fresh','set stable to move fresh'))
    reject(nested.replace('set candidate to move fresh','set candidate to move witness'))
    unit.write_text(nested.replace('/dev/null','/dev/null/missing'))
    assert run('run',unit)=='0\n0\n0\n'
    print('PASS nested publication, live sibling loan, failed open, invalid origin and destination')
    f=src/'tree.idiom'
    tree=f.read_text()
    assert run('run',f,'--','A')=='parent\n1\nA\n0\nparent\n2\nA\n0\nparent\n1\nA\n0\n'
    assert run('run',f)=='missing channel argument\n'
    reject(tree.replace('list of Node','list of Missing'))
    reject(tree.replace('append leaf','append branches'))
    reject(tree.replace('append parent into branches\n','append parent into branches\n'*32))
    reject(tree.replace('children of type list of Node','children of type Node'))
    print('PASS recursive snapshots, capacity and type refusals, atomic missing argument recovery')
    f=src/'requests.idiom'
    s=f.read_text()
    assert run('run',f)=='ready\n'
    reject(s.replace('2000','0'))
    reject(s.replace('        recover','            await process child\n        recover'))
    reject(s.replace('        recover','            await all requests within 5 milliseconds\n        recover'))
    print('PASS shared deadline, completed group and duplicate completion refusals')
    for source in [f,src/'tree.idiom',src/'nested.idiom']:
        run('fmt','--check',source)
    print('PASS native format checks')
