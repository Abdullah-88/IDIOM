import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r101/mixed.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    for cancel in (False,True):
        text=code
        if cancel:
            text=code[:code.index('            await all')]+'            cancel all requests\n'+code[code.index('        recover'):]
        build(text)
        with sp.Popen([d/'unit','00ff'],stdout=sp.PIPE,stderr=sp.PIPE,env=env) as p:
            with server.accept()[0] as peer:
                peer.settimeout(8)
                if not cancel:
                    assert peer.recv(2,socket.MSG_WAITALL)==b'\x00\xff'
                    peer.sendall(b'A\0BC')
                out,err=p.communicate(timeout=10)
                assert not p.returncode and not err,(out,err)
                index,rest=out.split(b'\n',1)
                assert index in (b'0',b'1',b'2',b'3') and rest==b'51\n'+(b'' if cancel else b'ready\nA\x00BC'),out
                if not cancel:assert peer.recv(1)==b''
    print('PASS source mixed integer channel, DNS, TCP and process readiness, binary result retention and cancellation')
