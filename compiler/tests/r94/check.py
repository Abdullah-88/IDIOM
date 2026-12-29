"""R94 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r94'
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
    assert run('run',src/'dispose.idiom')=='2\nDB\n0\n0\n3\nCBA\n0\n-1\n66\n2\nDB\n0\n'
    print('PASS rollback, successful replacement and cleanup')
    assert run('run',src/'channel.idiom','--','1','2')=='parent\n1\n1\n0\n1\n0\nparent\n1\n1\n0\nparent\n2\n1\n0\nparent\n1\n1\n0\n'
    print('PASS joined recursive channel snapshots')
    tree=src/'tree.idiom'
    assert run('run',tree,'--','/dev/null','/dev/zero')=='-1\n0\n'
    assert run('run',tree,'--','/dev/null','/dev/null/missing')=='failed\n'
    reject(tree.read_text().replace('branches as move','document as move'))
    reject(tree.read_text().replace('document from','payload from'))
    reject((src/'channel.idiom').read_text().replace('joined with subset','joined with absent'))
    reject((src/'dispose.idiom').read_text().replace('reverse data','reverse unknown'))
    print('PASS reordered and renamed recursive fields, move checks and rejection atomicity')
    p=sp.run([sys.executable,root/'tools/step-r94.py',exe,tree,'/dev/null','/dev/zero'],input=b'break 14\nbreak 19\ncontinue\nlocals\ncontinue\nlocals\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=40)
    assert p.returncode==0 and p.stdout==b'-1\n0\n',p
    for field in (b"'nodes.length': 0",b"'nodes.length': 1",b"'leaf.live': 1",b"'root.branches.length': 2"):
        assert field in p.stderr,p
    print('PASS live node state, accumulating list length and renamed field inspection')
    guard=src/'guard.idiom'
    observed=run('run',guard)
    assert observed=='2\n\n0\n0\n6\n界éA\n0\n-1\n66\n2\n\n0\n',observed
    reject(guard.read_text().replace('otherwise','otherwise then'))
    reject(guard.read_text().replace('                reverse data\n',''))
    print('PASS conditional disposal, UTF-8 reversal and rejected malformed guards')
    pool=src/'pool.idiom'
    for size in [3,5,6,7,9,16,32,64]:
        assert run('run',pool,'--','1','2',str(size))=='1\n2\n1\n2\n'
    run('build',pool,'-o',out.with_suffix('.exe'))
    for size in ['0','1','2','4','65537','-1','x','99999']:
        assert sp.run([out.with_suffix('.exe'),'1','2',size],capture_output=True,timeout=5).returncode
    reject(pool.read_text().replace('length of locks','length of missing'))
    reject(pool.read_text().replace('size integer from argument at index 2','size integer from argument at index 64'))
    print('PASS 8 independent pool sizes, aliased indices, bounds and malformed sizes')
