import sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    folder=Path(tmp)
    src=folder/'src'
    src.mkdir()
    def run(path,*args,status=0):
        p=sp.run([sys.executable,root/'tools/format-tree.py',sys.argv[1],path,*args],capture_output=True,timeout=120)
        assert p.returncode==status,p
        return p.stdout
    for name in ('fields','group','events','pool'):
        raw=(root/f'examples/r84/{name}.idiom').read_bytes()
        (src/(name+'.idiom')).write_bytes(raw.replace(b'\n',b'  \n',1))
    before=[p.read_bytes() for p in sorted(src.iterdir())]
    diff=run(src,'--diff','--jobs','2',status=1)
    assert diff==run(src,'--diff',status=1) and diff.count(b'--- a/')==4
    run(src,folder/'out','--jobs','2')
    assert not run(folder/'out','--check','--jobs','2')
    assert before==[p.read_bytes() for p in sorted(src.iterdir())]
    (src/'bad.idiom').write_text('broken\n')
    run(src,folder/'fail','--jobs','2',status=2)
    assert not (folder/'fail').exists()
    print('PASS deterministic parallel diffs, unchanged input, idempotent tree and no partial output')
