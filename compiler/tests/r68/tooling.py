"""R68 native DWARF, staged formatting and optimization checks."""
import os,sys,tempfile,subprocess,json
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,**env):
    return subprocess.check_output(args,timeout=60,env={**os.environ,**env})
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    original=d/'src'
    original.mkdir()
    for name in ('connect','locks','recover','cancel'):
        source=(here/(name+'.idiom')).read_bytes()
        (original/(name+'.idiom')).write_bytes(source.rstrip()+b'    \n')
    run(sys.executable,root/'tools/format-tree.py',exe,original,d/'out')
    for path in (d/'out').glob('*.idiom'):
        assert path.read_bytes()==(here/path.name).read_bytes()
    print('PASS staged R68 project formatting')
    run(exe,'debug','--build',here/'connect.idiom',d/'debug')
    lines=run('readelf','--debug-dump=decodedline',d/'debug/program').splitlines()
    for n in (4,5,6,7):
        assert any(line.split()[:2]==[b'source.idiom',str(n).encode()] for line in lines),n
    print('PASS connect start, cancel and await DWARF')
    bundle=d/'record-debug'
    meta=json.loads(run(sys.executable,root/'tools/record-graph.py','--debug',exe,here/'records.idiom',bundle))
    assert meta==json.loads((bundle/'records.json').read_text())
    assert (bundle/'records.idiom').read_bytes()==(here/'records.idiom').read_bytes()
    assert run(bundle/'program')==b'ready\n0\n1\nready\n0\n10\n'
    for i,line in enumerate((bundle/'source.idiom').read_text().splitlines()):
        if line.startswith('        send '):
            assert (bundle/'records.idiom').read_text().splitlines()[meta['source_lines'][i]-1].startswith('        send ')
    print('PASS record debug line map and executable')
    for opt in ['-O0','-Og','-O2','-O3','-Os']:
        binary=d/opt
        run(exe,'build',here/'recover.idiom','-o',binary,IDIOM_OPT=opt)
        assert run(binary)==b'ready\n'
        assert run(binary,'arg')==b'stopped\n'
        print('PASS graph recovery',opt)
