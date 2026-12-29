"""Exercise real independent objects, transitive edges and negative admission."""
from pathlib import Path
import os, select, socket, subprocess, sys, tempfile
here = Path(__file__).resolve().parent
root = here.parents[1]
exe = Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args, status=0):
    p = subprocess.run([exe,*args],capture_output=True,timeout=30)
    assert p.returncode == status,(args,p.returncode,p.stderr[:1500])
with tempfile.TemporaryDirectory() as tmp:
    store = Path(tmp)
    for name,sig,deps in [('passStream','SS',[]),('keep','LL',[]),('acceptPeer','SL',[]),('welcome','SLIF',['acceptPeer'])]:
        run('resource-pack',here/(name+'.idiom'),store,name,*deps)
        assert (store/(name+'.r60')).read_text().splitlines()[0].split()[-1]==sig
        print('PASS provider',name,sig,flush=True)
    client=here/'client.idiom'
    binary=store/'client'
    run('resource-link',client,store,binary,'keep','welcome','passStream')
    with subprocess.Popen([binary],stdout=subprocess.PIPE,stderr=subprocess.PIPE) as p:
        assert select.select([p.stdout],[],[],5)[0]
        port=int(p.stdout.readline())
        with socket.create_connection(('127.0.0.1',port),timeout=3) as sock:
            assert sock.recv(1)==b'Z'
            sock.sendall(b'A')
        out,err=p.communicate(timeout=5)
        assert (p.returncode,out,err)==(0,b'0\n65\n0\n',b''),(out,err)
    print('PASS linked listener and stream transfer')
    for old,new in [('ready and 90','ready and ready plus 1'),('ready and 90','server and 90'),
                    ('ready and 90','inputFile and 90'),('response of type TcpResource','response of type FileResource')]:
        bad=store/'bad.idiom'
        bad.write_text(client.read_text().replace(old,new))
        run('resource-link',bad,store,store/'rejected','keep','welcome','passStream',status=3)
        assert not (store/'rejected').exists()
        print('PASS reject',new)
    for name in ['acceptPeer.o','acceptPeer.r60']:
        path=store/name
        saved=path.read_bytes()
        path.write_bytes(saved+b'X')
        run('resource-link',client,store,store/'rejected','keep','welcome','passStream',status=3)
        assert not (store/'rejected').exists()
        path.write_bytes(saved)
        print('PASS reject tampered transitive',name)
    src=(here.parent/'r61/server.idiom').read_text()
    for old,new in [('port at server','byte at server'),('byte at response','port at response'),
                    ('give back stream','give back stream plus 1'),('send 90','send stream plus 1'),
                    ('giving back TcpResource','giving back TcpListener')]:
        bad.write_text(src.replace(old,new))
        dest=store/'rejected.c'
        dest.write_text('KEEP')
        for flags in [[],['--ownership-required']]:
            run('emit',*flags,bad,dest,status=2)
            assert dest.read_text()=='KEEP'
        print('PASS reject',new)
