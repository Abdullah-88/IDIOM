"""R68 integration, semantic evidence, and atomic rejection."""
import json,os,socket,subprocess,sys,tempfile
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
root=here.parents[1]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    p=subprocess.run(args,timeout=30,capture_output=True)
    if p.returncode!=status:raise RuntimeError((args,p.returncode,p.stderr[:500]))
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'unit.idiom'
    def evidence(path):
        out=d/'plan.json'
        run(exe,'semantic','--ownership-required',path,out)
        return json.loads(out.read_text())
    def reject(data,reason):
        src.write_text(data)
        out=d/'out.c'
        out.write_bytes(b'KEEP')
        run(exe,'emit','--ownership-required',src,out,status=2)
        assert out.read_bytes()==b'KEEP'
        print('PASS reject',reason)
    assert run(exe,'run',here/'cancel.idiom')==b''
    print('PASS cancellation without await')
    net=(here/'connect.idiom').read_text()
    tasks=evidence(here/'connect.idiom')['connect_tasks']
    assert [(x['name'],x['operation']) for x in tasks]==[('first','await'),('second','cancel')]
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0))
        listener.listen()
        listener.settimeout(6)
        src.write_text(net.replace('12345',str(listener.getsockname()[1])))
        run(exe,'build',src,'-o',d/'net')
        with subprocess.Popen([d/'net'],stdout=subprocess.PIPE) as p:
            try:
                with listener.accept()[0] as peer:
                    peer.settimeout(4)
                    assert peer.recv(1)==b'A'
                    peer.sendall(b'Z')
                assert p.communicate(timeout=6)[0]==b'90\n0\n' and p.returncode==0
            finally:
                if p.poll() is None:p.kill()
    print('PASS concurrent dial start, cancel, await, read, send and close')
    for old,new in [('cancel task second','cancel task first'),('await task first','await task second'),('cancel task second','show 0'),('create second','create first'),('await task first','await task absent')]:
        reject(net.replace(old,new),new)
    graph=here/'recover.idiom'
    assert run(exe,'run',graph)==b'ready\n'
    assert run(exe,'run',graph,'--','x')==b'stopped\n'
    assert evidence(graph)['task_failure_handler']
    print('PASS dynamic active dependencies and TaskFailure recovery')
    reject(graph.read_text().replace('show failure','show missing'),'unbound handler')
    reject(graph.read_text().replace(' if active',''),'incompatible guard')
    locks=here/'locks.idiom'
    assert run(exe,'run',locks)==b'0\n0\n'
    assert run(exe,'run',locks,'--','x')==b'1\n1\n1\n'
    nodes=evidence(locks)['graph_nodes']
    assert [int(n['dependencies'],16) for n in nodes]==[0,1,3]
    print('PASS scoped exclusion across inactive middle node')
    reject(locks.read_text().replace('first under lock output','first under lock output after lastJob'),'lock cycle')
    tool=root/'tools/resource-template.py'
    blob=d/'mixed.gt'
    run(sys.executable,tool,'export',here/'mixed.idiom',blob)
    run(sys.executable,tool,'specialize',exe,blob,d,'FileResource,integer')
    assert (d/'mixed.r60').read_text().splitlines()[0].endswith(' FBIFB')
    run(exe,'resource-link',root/'tests/r65/client.idiom',d,d/'client','mixed')
    assert run(d/'client')==b'0\n42\n0\n-1\n0\n0\n0\n'
    print('PASS independent integer and resource specialization')
    for arg in ('Stamp','list of Stamp','optional Stamp'):
        src.write_text((here/'nominal.idiom').read_text().replace('Branch of Stamp','Branch of '+arg))
        assert run(exe,'run',src)==b'ok\n'
        print('PASS closed nominal recursive reset',arg)
