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
    args=[sys.executable,root/'tools/resolve-r89.py',sys.argv[1],store,cache,'observe',
          'observe:Owned=FileResource,Witness=FileResource','relay:T=FileResource','identity:T=FileResource']
    def run(*opts):
        return json.loads(sp.check_output([*args,*opts],timeout=90))
    def native(lo,hi,fail=False):
        p=sp.run([sys.argv[1],'resource-resolve',store,cache,'observe',lo,hi,*args[6:]],text=True,capture_output=True,timeout=90)
        if fail:
            assert p.returncode and not p.stdout,p
        else:
            assert p.returncode==0,p
            return p.stdout.strip(),p.stderr
    a=run()
    path,log=native('1.0.0','2.0.0')
    assert path==a['specialization'] and 'observe 1.10.0 ' in log,(path,log,a)
    for lo,hi in [('0.1.0','0.9.0'),('1.0.0','1.0.0'),('1.00.0','2.0.0')]:
        native(lo,hi,True)
    b=run('--range','identity','1.0.0','2.0.0')
    assert a['closure']['identity']['version']=='2.0.0'
    assert b['closure']['identity']['version']=='1.10.0'
    assert a['specialization']==b['specialization']
    assert sp.run([*args,'--range','relay','0.1.0','1.0.0'],capture_output=True).returncode==2
    leaf=store/'identity/2.0.0.idt'
    leaf.write_bytes(b'corrupt')
    assert run()['closure']['identity']['version']=='1.10.0'
    print('PASS numeric version selection, interval conflict, bad pin fallback and binary cache hit')
    # A newer root has a real but currently uninstalled binary dependency.
    text=(root/'examples/r77/observe.idiom').read_text()
    source=d/'other.idiom'
    source.write_text(text.replace('observe','inspectOwner').replace('        create nextOwner of type Owned set to relay taking input\n        give back nextOwner','        give back input'))
    sp.run([sys.argv[1],'resource-binary-template',source,d,'inspectOwner'],check=True)
    source.write_text(text.replace('relay taking input','inspectOwner taking input and inspection'))
    sp.run([sys.argv[1],'resource-binary-template',source,d,'observe','inspectOwner'],check=True)
    source.unlink()
    (d/'observe.idt').rename(store/'observe'/'3.0.0.idt')
    assert run()['closure']['observe']['version']=='2.0.0'
    assert 'observe 2.0.0 ' in native('1.0.0','4.0.0')[1]
    (store/'inspectOwner').mkdir()
    (d/'inspectOwner.idt').rename(store/'inspectOwner'/'1.0.0.idt')
    args=args[:-2]+['inspectOwner:Owned=FileResource,Witness=FileResource']
    newest=run()
    assert newest['closure']['observe']['version']=='3.0.0' and newest['specialization']!=a['specialization']
    print('PASS newest incompatible root skipped, new specialization after installing dependency')

    path,log=native('1.0.0','4.0.0')
    assert path==newest['specialization'] and 'inspectOwner 1.0.0 ' in log and 'observe 3.0.0 ' in log
    print('PASS native resolver interval, pinned fallback, version upgrade and cache parity')
