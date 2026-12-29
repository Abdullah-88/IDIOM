import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r94/functions.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    for fail in (False,True,None,'mixed'):
        mixed=fail=='mixed'
        if mixed:
            code=(root/'examples/r94/mixed.idiom').read_text().replace('38587',str(server.getsockname()[1]))
            fail=False
        build(code.replace("1500 milliseconds","100 milliseconds") if fail is None else code.replace('from index 1','from index 3') if fail else code)
        for _ in range(4):
            p=sp.Popen([d/'unit','00ff','abcd'],env=env,stdout=sp.PIPE,stderr=sp.PIPE)
            with server.accept()[0] as slow,server.accept()[0] as fast:
                for sock,data in [(slow,b'\0\xff'),(fast,b'\xab\xcd')]:
                    sock.settimeout(6)
                    assert sock.recv(2,socket.MSG_WAITALL)==data
                reply=b'A\0\xffB'
                frame=(reply[1:3]+reply)[::-1]
                fast.sendall(reply)
                if fail is None:
                    out,err=p.communicate(timeout=5)
                    assert not p.returncode and out==b"request group timeout\n" and not err,(out,err)
                    assert slow.recv(1)==fast.recv(1)==b""
                    continue
                slow.sendall(b"1234")
                if not fail:
                    assert fast.recv(len(frame),socket.MSG_WAITALL)==frame
                    fast.sendall(b'\0OK')
                out,err=p.communicate(timeout=5)
                assert p.returncode==0 and not err,(out,err)
                if mixed:
                    assert out.startswith(b'ready\n'),out
                    out=out[6:]
                assert out==(b'invalid byte range\n' if fail else b'6\n'+frame+b'\0OK'),out
                assert slow.recv(1)==fast.recv(1)==b''
print('PASS mixed process and binary exchanges, concurrent barrier, group timeout and reversed binary slice, concatenation, second exchange, embedded zeros and invalid slice recovery')
