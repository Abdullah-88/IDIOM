import hashlib,json,os,subprocess as sp,tempfile,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
src=root/'examples/r75/providers'
def run(*args,rc=0):
    p=sp.run(args,capture_output=True,text=True,timeout=90)
    assert p.returncode==rc,(args,p.returncode,p.stderr[:500])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    spec=dict(root='observe',version='1.0.0',providers={})
    for name,prev in [('identity',None),('relay','identity'),('observe','relay')]:
        template=d/(name+'.igt')
        run(sys.executable,root/'tools/resource-template.py','export',src/(name+'.idiom'),template)
        spec['providers'][name]=dict(template=template.name,sha256=hashlib.sha256(template.read_bytes()).hexdigest(),types=['FileResource'],version='1.0.0',dependencies={prev:'1.0.0'} if prev else {})
    def install(out,rc=0):
        f=d/'manifest.json'
        f.write_text(json.dumps(spec))
        result=run(sys.executable,root/'tools/providers.py',exe,f,d/out,'--cache',d/'cache',rc=rc)
        assert (d/out).exists()==(rc==0)
        return result
    assert install('a').count('compile')==3
    assert install('b').count('reuse')==3
    spec['providers']['identity']['dependencies']={'observe':'1.0.0'}
    install('cycle',2)
    spec['providers']['identity']['dependencies']={}
    spec['providers']['identity']['version']='2.0.0'
    install('conflict',2)
    spec['providers']['relay']['dependencies']['identity']='2.0.0'
    assert install('c').count('compile')==3
    template.write_bytes(b'bad')
    install('badpin',2)
    for item in d.glob('*.igt'):item.unlink()
    run(exe,'resource-link',src/'client.idiom',d/'c',d/'client','observe')
    assert run(d/'client')=='0\n-1\n0\n0\n'
    print('PASS consumer specialization, exact versions, cache reuse and transitive invalidation, cycle, pin and conflict rejection')
