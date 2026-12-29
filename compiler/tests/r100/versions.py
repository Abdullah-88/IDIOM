import json, subprocess as sp, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    store=d/'store'
    cache=d/'cache'
    cache.mkdir()
    for v in ('1.9.0','1.10.0'):
        work=d/v
        work.mkdir()
        for name,deps in [('identity',[]),('relay',['identity']),('observe',['relay'])]:
            src=root/('examples/r77' if name=='observe' else 'examples/r75/providers')/(name+'.idiom')
            sp.run([sys.argv[1],'resource-binary-template',src,work,name,*deps],check=True)
            folder=store/name
            folder.mkdir(parents=True,exist_ok=True)
            (folder/(v+'.idt')).write_bytes((work/(name+'.idt')).read_bytes())
    for name in ('identity','relay','observe'):
        (store/name/'2.0.0.idt').write_bytes((store/name/'1.9.0.idt').read_bytes())
    args=[sys.executable,root/'tools/resolve-r100.py',sys.argv[1],store,cache,'observe',
          'observe:Owned=FileResource,Witness=FileResource','relay:T=FileResource','identity:T=FileResource']
    def run(*opts):
        return json.loads(sp.check_output([*args,*opts],timeout=90))
    lock=d/'closure.json'
    a=run('--range','identity','1.0.0','2.0.0','--range','identity','1.10.0','2.1.0','--write-lock',lock)
    assert a['closure']['identity']['version']=='1.10.0'
    assert run('--locked',lock)==a
    def reject(*opts):
        assert sp.run([*args,*opts],capture_output=True).returncode>0
    reject('--locked',lock,'--range','identity','2.0.0','3.0.0')
    reject('--range','relay','1.0.0','2.0.0','--range','relay','2.0.0','3.0.0')
    path=store/'identity'/'1.10.0.idt'
    path.write_bytes(path.read_bytes()+b'!')
    reject('--locked',lock)
    print('PASS intersected version constraints, locked replay and dependency drift refusal')
