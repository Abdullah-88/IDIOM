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
    code=(root/'examples/r88/duplex.idiom').read_text().replace('38587',str(server.getsockname()[1]))
    d=Path(tmp)
    def build(text):
        f=d/'program.idiom'
        f.write_text(text)
        sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],check=True,timeout=40)
        sp.run([cc,'-std=c99','-pthread','-O1','-g','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
    build(code)
    data=bytes(range(256))*256
    payload=data[:60000]
    with tempfile.TemporaryFile() as out:
        child=sp.Popen([d/'unit',payload.hex(),'000aff'],stdout=out,stderr=sp.PIPE,env=env)
        with server.accept()[0] as client,client.makefile('rb') as stream:
            client.settimeout(5)
            client.sendall(data)
            assert stream.read(len(payload))==payload
            client.sendall(data[::-1])
            assert stream.read(3)==b'\x00\n\xff'
            assert not stream.read(1)
        _,err=child.communicate(timeout=5)
        out.seek(0)
        assert not child.returncode and not err and out.read()==data+data[::-1],err
    print('PASS',cc,'binary duplex two exchanges including NUL and all byte values')
    for bad in ['ff0','xz']:
        assert sp.check_output([d/'unit',bad,'00'],env=env,timeout=6)==b'invalid hex bytes\n'
    print('PASS',cc,'odd and invalid hex recovery')
