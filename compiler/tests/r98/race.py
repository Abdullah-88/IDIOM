import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r98/race.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    build(code)
    for winner in (0,1,None):
        with sp.Popen([d/'unit','0001','0203'],stdout=sp.PIPE,env=env) as p:
            with server.accept()[0] as a,server.accept()[0] as b:
                peers={}
                for conn in (a,b):
                    conn.settimeout(5)
                    peers[conn.recv(2,socket.MSG_WAITALL)]=conn
                if winner is not None:
                    payload=bytes([winner,0,128,255])
                    peers[[b'\0\1',b'\2\3'][winner]].sendall(payload)
                result=p.communicate(timeout=6)[0]
                assert not p.returncode and (result==payload if winner is not None else b'timeout' in result),result
                for conn in peers.values():assert conn.recv(1)==b''
    print('PASS either winner, cancellation and timeout')
