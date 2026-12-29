"""One TCP peer for two framed exchanges, plus failure paths."""
import os,socket,subprocess as sp,sys,tempfile,threading
from pathlib import Path
exe,cc=sys.argv[1:]
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    server.listen(8)
    server.settimeout(10)
    code=(root/'examples/r87/stream.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    def start():
        return sp.Popen([d/'unit','x'*32000,'second'],env=env,stdout=sp.PIPE,stderr=sp.PIPE)
    def finish(proc,expected):
        out,err=proc.communicate(timeout=7)
        assert out==expected and not err and not proc.returncode,(out[:120],err[:120],proc.returncode)
    build(code)
    for turn in range(5):
        child=start()
        with server.accept()[0] as client,client.makefile('rb') as stream:
            client.settimeout(5)
            assert stream.readline()==b'x'*32000+b'\n'
            client.sendall(b'one')
            client.sendall(b'\n')
            assert stream.readline()==b'second\n'
            client.sendall(b'two\n')
            assert stream.read(1)==b''
        finish(child,b'one\ntwo\n')
    print('PASS',cc,'five repeated two-round persistent TCP conversations')
    child=start()
    with server.accept()[0] as client,client.makefile('rb') as stream:
        assert stream.readline().endswith(b'\n')
        finish(child,b'exchange timeout\n')
        assert stream.read(1)==b''
    child=start()
    with server.accept()[0] as client,client.makefile('rb') as stream:
        assert stream.readline().endswith(b'\n')
    finish(child,b'stream closed\n')
    build(code[:code.index('            await')]+'            cancel stream client\n'+code[code.index('        recover'):])
    finish(start(),b'')
    print('PASS',cc,'timeout cleanup, EOF recovery and pending stream cancellation')
