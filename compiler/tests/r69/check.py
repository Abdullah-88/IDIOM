"""Native record, specialized binary and experimental network tests."""
import os,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    p=subprocess.run(args,timeout=40,capture_output=True)
    if p.returncode!=status:raise RuntimeError((args,p.returncode,p.stderr[:400]))
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=here.parent/'r68'/'records.idiom'
    run(exe,"build",src,"-o",d/"records")
    for n in range(3):
        expected=f'ready\n{n}\n{n+1}\nready\n{n}\n{n+10}\n'.encode()
        assert run(d/'records',*(['x']*n))==expected*(1 if n==0 else 2)
        print('PASS nested record snapshot',n)
    for old,new in [('body as info\n            sequence as saved','body as view\n            sequence as saved'),
                    ('count from view','unknown from view'),('body from message','sequence from message'),
                    ('send reply','send info'),('sequence as saved','sequence as unknown'),
                    ('label as "ready"','label as 4'),('property count','property label')]:
        bad=d/'bad.idiom'
        bad.write_text(src.read_text().replace(old,new))
        run(exe,"emit","--ownership-required",bad,d/'invalid',status=2)
        assert not (d/'invalid').exists()
        print('PASS reject',new.splitlines()[0])
    tool=root/'tools/binary-contract.py'
    def contract(*args,status=0):
        return run(sys.executable,tool,*args,status=status)
    blob=d/'identity.bundle'
    source=d/'provider.idiom'
    source.write_bytes((root/'tests/r64/identity.idiom').read_bytes())
    families={'TcpListener':'LL','TcpResource':'SS','FileResource':'FF'}
    contract('publish',exe,blob,source,'identity',*families)
    source.unlink()
    for family,sig in families.items():
        contract('install',exe,blob,d/family,'identity',family)
        assert (d/family/'identity.r60').read_text().splitlines()[0].endswith(' '+sig)
    for compiler,typ in [(exe,'Unknown'),(src,'FileResource')]:
        contract('install',compiler,blob,d/'bad','identity',typ,status=2)
        assert not (d/'bad').exists()
    blob.write_bytes(blob.read_bytes()+b'!')
    contract('install',exe,blob,d/'bad','identity','FileResource',status=2)
    assert not (d/'bad').exists()
    print('PASS binary specialization selection and integrity')
    blob=d/'mixed.bundle'
    source.write_bytes((root/'tests/r68/mixed.idiom').read_bytes())
    contract('publish',exe,blob,source,'mixed','FileResource,integer')
    source.unlink()
    contract('install',exe,blob,d/'store','mixed','FileResource,integer')
    run(exe,'resource-link',root/'tests/r65/client.idiom',d/'store',d/'client','mixed')
    assert run(d/'client')==b'0\n42\n0\n-1\n0\n0\n0\n'
    print('PASS source-free mixed borrowed and consuming client')
    import socket,select
    tool=root/'tools/stream-tasks.py'
    net=(here/'stream.idiom').read_text()
    for host,endpoint in [('127.0.0.1','0'),('::1','"[::1]:0"')]:
        src=d/'server.idiom'
        src.write_text(net.replace('listen at 0','listen at '+endpoint))
        binary=d/('server'+endpoint.replace(':','_'))
        run(sys.executable,tool,exe,src,binary)
        for reply,want in [(b'Z',b'90'),(b'',b'-1')]:
            with subprocess.Popen([binary],stdout=subprocess.PIPE) as p:
                try:
                    assert select.select([p.stdout],[],[],6)[0]
                    port=int(p.stdout.readline())
                    with socket.create_connection((host,port),timeout=5) as sock:
                        assert sock.recv(1)==b'A'
                        sock.sendall(reply)
                        sock.shutdown(socket.SHUT_WR)
                        assert sock.recv(1)==b''
                    assert p.stdout.read()==want+b'\n0\n0\n'
                    assert p.wait(timeout=5)==0
                finally:
                    if p.poll() is None:p.kill()
        print('PASS',host,'accept, send, receive, EOF and three cancellations')
    for old,new in [('cancel task first','cancel task second'),('await task writer','await task discarded'),
                    ('send 65','send 256'),('cancel task skipped','show read resource close at client'),
                    ('show await task reader','show 4')]:
        src.write_text(net.replace(old,new))
        run(sys.executable,tool,exe,src,d/'invalid',status=2)
        assert not (d/'invalid').exists()
    print('PASS five invalid network lifetimes and values')
    debug=d/'debug'
    run(sys.executable,root/'tools/debug-records.py',exe,here.parent/'r68/records.idiom',debug)
    assert run(debug/'program')==b'ready\n0\n1\nready\n0\n10\n'
    lines=run('readelf','--debug-dump=decodedline',debug/'program').decode()
    mapped={int(x[1]) for row in lines.splitlines() if len(x:=row.split())>=2 and x[0]=='records.idiom' and x[1].isdigit()}
    assert {12,16,19,22,23,24}.issubset(mapped),mapped
    print('PASS native record mapping and original DWARF lines')
