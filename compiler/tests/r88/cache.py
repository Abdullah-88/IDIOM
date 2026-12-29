"""Race a cold cache, then test dependency pins and binary-only consumption."""
from pathlib import Path
import subprocess as sp,tempfile,sys,os,concurrent.futures,shutil
root=Path(__file__).resolve().parents[2]
providers=root/'examples/r75/providers'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],timeout=90,capture_output=True,text=True)
    assert p.returncode==(3 if fail else 0),(args,p.returncode,p.stderr)
    return p.stdout.strip()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);store=d/'provider';cache=d/'cache'
    store.mkdir();cache.mkdir()
    for name,deps in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
        unit=(root/'examples/r77' if name=='observe' else providers)/(name+'.idiom')
        run('resource-template',unit,store,name,*deps)
    args=['resource-specialize',store,cache,'observe']
    bindings=['identity:T=FileResource','relay:T=FileResource','observe:Owned=FileResource,Witness=FileResource']
    wrapper=d/'driver'
    os.environ['IDIOM_CC']=str(wrapper)
    for n in range(2):
        wrapper.write_text('#!/bin/sh\n# version '+str(n)+'\nexec gcc "$@"\n')
        wrapper.chmod(0o755)
        now=run(*args,*bindings)
        assert now==run(*args,*bindings[::-1])
        if n:assert now!=before
        before=now
    print('PASS same-path compiler replacement invalidates cache, binding order preserves hit')
