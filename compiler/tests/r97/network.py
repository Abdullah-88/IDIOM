import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r97/functions.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    build(code)
    p=sp.Popen([d/'unit','0001','0203'],stdout=sp.PIPE,env=env)
    for response in (b'abcd',b'ABCD'):
        with server.accept()[0] as conn:
            conn.settimeout(5)
            assert len(conn.recv(2,socket.MSG_WAITALL))==2
            conn.sendall(response)
    result=p.communicate(timeout=10)[0]
    assert not p.returncode and result==b'ABCD',result
    print('PASS binary AND and group cancellation')
    # Keep one peer silent until cancellation. Identify the peers by request bytes.
    pending=code.replace('            await all requests within 1500 milliseconds\n','')
    pending=pending.replace('            create other of type ByteBuffer set to await exchange on slow\n','').replace('taking reply and other','taking reply and reply')
    build(pending)
    with sp.Popen([d/'unit','0001','0203'],stdout=sp.PIPE,env=env) as p:
        with server.accept()[0] as a,server.accept()[0] as b:
            peers={}
            for conn in (a,b):
                conn.settimeout(4)
                peers[conn.recv(2,socket.MSG_WAITALL)]=conn
            peers[b'\x02\x03'].sendall(b'\x00'*4)
            assert peers[b'\0\1'].recv(1)==b''
            result=p.communicate(timeout=3)[0]
            assert not p.returncode and result==bytes(4),result
    print('PASS cancellation closes unresponsive peer and retains four zero bytes')
    build(code.replace('bitwise and','bitwise or'))
    with sp.Popen([d/'unit','0001','0203'],stdout=sp.PIPE,env=env) as p:
        for response in (bytes([0,0x80,0x55,4]),bytes([0,1,0xaa,2])):
            with server.accept()[0] as conn:
                conn.settimeout(5)
                assert len(conn.recv(2,socket.MSG_WAITALL))==2
                conn.sendall(response)
        result=p.communicate(timeout=10)[0]
        assert not p.returncode and result==bytes([0,129,255,6]),result
    print('PASS OR with embedded zero and high bytes')
