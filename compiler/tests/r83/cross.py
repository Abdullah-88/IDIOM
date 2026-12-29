"""Relocation of an owner with two independently named borrowed type parameters."""
import subprocess as sp,sys,tempfile,os
from pathlib import Path
root=Path(__file__).resolve().parents[2]
provider=root/'examples/r75/providers'
with tempfile.TemporaryDirectory() as tmp:
    store=Path(tmp)
    source=store/'module.idiom'
    for name,deps in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        if name=='observe':
            text=(root/'examples/r77/observe.idiom').read_text()
            source.write_text(text.replace('and Witness taking','and Witness and Other taking').replace('Witness giving','Witness and extra of type borrowed Other giving').replace('        create nextOwner','        show read resource byte at extra\n        create nextOwner'))
        else:source.write_bytes((provider/(name+'.idiom')).read_bytes())
        sp.run([sys.argv[1],'resource-binary-template',source,store,name,*deps],check=True,timeout=30)
        source.unlink()
    moved=store/'moved'
    moved.mkdir()
    for p in store.glob('*.idt'):
        assert b'inspection' not in p.read_bytes()
        p.rename(moved/p.name)
    client=store/'client.idiom'
    client.write_text((provider/'client.idiom').read_text().replace('            create result','            create otherFile of type FileResource set to read resource open at "/dev/null"\n            create result').replace('and witness\n','and witness and otherFile\n').replace('        recover','            show read resource close at otherFile\n        recover'))
    for compiler,cc in zip(sys.argv[1:],('gcc','clang')):
        binary=store/cc
        sp.run([compiler,'resource-instantiate',client,moved,binary,'observe','observe:Owned=FileResource,Witness=FileResource,Other=FileResource','relay:T=FileResource','identity:T=FileResource'],env=dict(os.environ,IDIOM_CC=cc),check=True,timeout=60)
        assert sp.check_output([binary],timeout=10)==b'0\n-1\n-1\n0\n0\n0\n'
        print('PASS',cc,'relocated binary template with two borrowed witnesses')
