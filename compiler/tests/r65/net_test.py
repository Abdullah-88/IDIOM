import os,subprocess,socket,sys,tempfile,select
from pathlib import Path
here=Path(__file__).resolve().parent
exe=Path(sys.argv[1]).resolve()
os.environ['IDIOM_RUNTIME_DIR']=str(here.parents[1]/'bootstrap/user_runtime')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    subprocess.run([exe,'resource-pack',here/'observe.idiom',d,'observe'],check=True)
    assert (d/'observe.r60').read_text().split()[-1]=='ATCF'
    subprocess.run([exe,'resource-link',here/'server.idiom',d,d/'server','observe'],check=True)
    with subprocess.Popen([d/'server'],stdout=subprocess.PIPE) as proc:
        assert select.select([proc.stdout],[],[],6)[0]
        port=int(proc.stdout.readline())
        with socket.create_connection(('::1',port),timeout=4) as peer:
            peer.sendall(b'A')
            assert peer.recv(1)==b'Z'
        result=proc.communicate(timeout=6)[0]
        assert proc.returncode==0 and result==f'{port}\n65\n0\n0\n0\n'.encode(),result
    print('PASS borrowed IPv6 listener and stream with consumed file')
