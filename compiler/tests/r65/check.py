from pathlib import Path
import os,sys,subprocess,tempfile,socket,runpy,json
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
rt=root/'bootstrap/user_runtime'
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    r=subprocess.run(args,capture_output=True,timeout=30)
    assert r.returncode==status,(args,r.stderr[:600],r.stdout[:200])
    return r.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',rt,here/'rollback.c',rt/'idiom_shared_runtime.c','-o',d/'rollback')
    run(d/'rollback')
    print('PASS mixed frame rollback and disposal')
    src=d/'unit.idiom'
    provider=(here/'mixed.idiom').read_text()
    client=(here/'client.idiom').read_text()
    whole=provider+client.split('\n',1)[1]
    src.write_text(whole)
    expected=b'0\n42\n0\n-1\n0\n0\n0\n'
    assert run(exe,'run','--ownership-required',src)==expected
    print('PASS mixed call')
    run(exe,'semantic','--ownership-required',src,d/'plan')
    verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
    verify(json.loads((d/'plan').read_text()))
    print('PASS mixed replay')
    run(exe,'resource-pack',here/'mixed.idiom',d,'mixed')
    assert (d/'mixed.r60').read_text().split()[-1]=='FBIFB'
    run(exe,'resource-link',here/'client.idiom',d,d/'client','mixed')
    assert run(d/'client')==expected
    print('PASS independent mixed result')
    for old,new in [('a and 42 and b','a and 42 and a'),('42 and b and c','42 and b and b'),('42 and b and c','42 and b and a'),('give back owned','give back leftFile'),('byte at rightFile','close at rightFile'),('close at c','close at b')]:
        src.write_text(whole.replace(old,new))
        dest=d/'file.c';dest.write_text('KEEP')
        run(exe,'emit','--ownership-required',src,dest,status=2)
        assert dest.read_text()=='KEEP'
        print('PASS reject',new)
    for name,want in [('graph',b'42\n42\n2\n'),('lists',b'[2]\n[2]\n')]:
        source=here.parent/'r64'/(name+'.idiom')
        assert run(exe,'run','--ownership-required',source,'--','a','b')==want
        print('PASS native graph',name)
    graph=(here.parent/'r64/graph.idiom').read_text()
    for label,bad in [('cycle',graph.replace('as first\n','as first after second\n')),('guard',graph.replace('and second when number of arguments at least 1','and second')),('unknown',graph.replace('after first','after unknown'))]:
        src.write_text(bad)
        run(exe,'emit',src,d/'invalid.c',status=2)
        print('PASS reject',label)
    for name in ['integer','boolean','string']:
        reset=(here.parent/'r64/reset.idiom').read_text().replace('Branch of integer','Branch of list of '+name)
        src.write_text(reset)
        assert run(exe,'run',src)==b'yes\n'
        print('PASS nested closed reset',name)
