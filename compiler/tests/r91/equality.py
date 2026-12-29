import os,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'provider.idiom'
    for name,dependencies in [('identity',[]),('relay',['identity'])]:
        src.write_text((root/'examples'/('r91' if dependencies else 'r75/providers')/(name+'.idiom')).read_text().replace('less than 1','is 0'))
        sp.run([sys.argv[1],'resource-binary-template',src,d,name,*dependencies],check=True,timeout=45)
        src.unlink()
    moved=d/'portable'
    moved.mkdir()
    for file in d.glob('*.idt'):
        assert b'nextOwner' not in file.read_bytes()
        file.rename(moved/file.name)
    for exe,cc in zip(sys.argv[1:],['gcc','clang']):
        target=d/cc
        sp.run([exe,'resource-instantiate',root/'examples/r85/client.idiom',moved,target,'relay','relay:T=FileResource','identity:T=FileResource'],env=dict(os.environ,IDIOM_CC=cc),timeout=60,check=True)
        for args in ([],['branch']):
            assert sp.check_output([target,*args],timeout=8)==b'-1\n0\n0\n'
        print('PASS',cc,'equality branch and both owner paths with deleted inputs and relocated providers')
