import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r89/cancel.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    repeated=code.replace('close stream fast','start exchange on fast sending hex argument at index 0 receiving 4 bytes within 2000 milliseconds\n            await exchange on fast\n            close stream fast')
    for timeout in (False,True):
        build(code.replace('2000','250') if timeout else repeated)
        for _ in range(3):
            p=sp.Popen([d/'unit','00ff','abcd'],env=env,stdout=sp.PIPE,stderr=sp.PIPE)
            with server.accept()[0] as slow,server.accept()[0] as fast:
                for s,data in [(slow,b'\0\xff'),(fast,b'\xab\xcd')]:
                    s.settimeout(3)
                    assert s.recv(2,socket.MSG_WAITALL)==data
                if not timeout:
                    fast.sendall(b'A\0\xffB')
                    assert slow.recv(1)==b''
                    assert fast.recv(2,socket.MSG_WAITALL)==b'\0\xff'
                    fast.sendall(b'next')
                out,err=p.communicate(timeout=3)
                assert not p.returncode and not err,(out,err)
                assert (b'time' in out if timeout else out==b'A\0\xffBnext'),out
                assert slow.recv(1)==fast.recv(1)==b''
print('PASS independent stream cancellation, fast stream reuse and timeout')
