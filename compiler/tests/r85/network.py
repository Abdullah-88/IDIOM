"""Loopback and process backpressure coverage for the mixed readiness group."""
from pathlib import Path
import os,sys,tempfile,subprocess as sp,socket
root=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as server:
    server.bind(('127.0.0.1',0))
    port=server.getsockname()[1]
    source=(root/'examples/r85/requests.idiom').read_text()
    prefix='            await all requests within 2000 milliseconds'
    probe=f'            create checkServer of type TcpProbe set to start connection to "127.0.0.1" at port {port}'
    code=source.replace(prefix,probe+'\n'+prefix)
    d=Path(tmp)
    def test(s,invalid=False):
        f=d/'test.idiom';f.write_text(s)
        p=sp.run([exe,'emit','--ownership-required',f,d/'unit.c'],capture_output=True,timeout=30)
        if invalid:
            assert p.returncode==2,p
            return
        assert not p.returncode,p
        sp.run([cc,'-std=c99','-O1','-g','-pthread','-I',root/'bootstrap/user_runtime','-fsanitize=address,undefined','-no-pie',d/'unit.c','-lm','-o',d/'unit'],check=True,timeout=90)
        result=sp.run([d/'unit'],timeout=8,capture_output=True,env=env)
        assert not result.returncode and not result.stderr,result
        return result.stdout
    test(code.replace(prefix,'            await resolution checkServer'),True)
    test(code.replace(prefix,'            cancel process checkServer\n'+prefix),True)
    assert test(code).endswith(b'connection failed\n')
    server.listen(5);server.settimeout(3)
    assert test(code)==b'ready\n'
    conn,_=server.accept()
    with conn:assert conn.recv(1)==b''
    assert test(code.replace(prefix,'            cancel connection checkServer\n'+prefix))==b'ready\n'
    assert test(code.replace(prefix,'            await connection checkServer within 2000 milliseconds\n'+prefix))==b'ready\n'
    server.accept()[0].close()
    assert test(code.replace('/bin/echo','/bin/sleep').replace('"ready"','"10"').replace('2000','100'))==b'request group timeout\n'
    print('PASS',cc,'mixed DNS TCP child readiness, refusal, cancellation, timeout, wrong-kind refusals')
