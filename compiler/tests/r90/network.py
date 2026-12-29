import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r90/result.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    for index in (2,4):
        build(code.replace('item at index 2','item at index '+str(index)))
        for _ in range(4):
            p=sp.Popen([d/'unit','00ff','abcd'],env=env,stdout=sp.PIPE,stderr=sp.PIPE)
            with server.accept()[0] as slow,server.accept()[0] as fast:
                for sock,data in [(slow,b'\0\xff'),(fast,b'\xab\xcd')]:
                    sock.settimeout(5)
                    assert sock.recv(2,socket.MSG_WAITALL)==data
                fast.sendall(b'A\0\xffB')
                out,err=p.communicate(timeout=5)
                assert p.returncode==0 and not err,(out,err)
                assert out==(b'4\n255\nA\0\xffB' if index==2 else b'4\nbyte index out of bounds\n'),out
                assert slow.recv(1)==fast.recv(1)==b''
print('PASS retained binary result after stream close, embedded NUL and bounds recovery')
