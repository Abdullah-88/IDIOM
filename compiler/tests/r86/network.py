"""TCP readiness coverage for the mixed readiness group."""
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
        result=sp.run([d/'unit','exchange'],timeout=8,capture_output=True,env=env)
        assert not result.returncode and not result.stderr,result
        return result.stdout
    import threading
    source=(root/'examples/r86/exchange.idiom').read_text().replace('38586',str(port))
    idle='\n'.join(s for s in source.splitlines() if 'create writer' not in s)+'\n'
    read=f'            create reader of type TcpReadRequest set to start read from "127.0.0.1" at port {port}'
    request='\n'.join(read if 'create server' in s else s for s in idle.splitlines())+'\n'
    test(request.replace(prefix,'            cancel write reader'),True)
    server.listen(4)
    server.settimeout(45)
    def send():
        with server.accept()[0] as conn:conn.sendall(b'x'*100000)
    thread=threading.Thread(target=send,daemon=True)
    thread.start()
    assert test(request)==b'x'*100000
    thread.join(2)
    server.close()
    def fresh(code):
        with socket.socket() as free:
            free.bind(("127.0.0.1",0))
            return code.replace("port "+str(port),"port "+str(free.getsockname()[1]))
    result=test(fresh(source))
    assert result==b'exchange',result
    assert test(fresh(idle).replace('2000','40'))==b'request group timeout\n'
    assert test(fresh(idle).replace(prefix,'            cancel accept server'))==b''
    print('PASS',cc,'TCP read 100000 bytes, accept/write, timeout, cancellation and wrong kind')
    mix='\n'.join(line for line in (root/'examples/r85/requests.idiom').read_text().splitlines() if 'create ' in line)
    mixed=source.replace(prefix,mix+'\n'+prefix)
    result=test(fresh(mixed))
    assert result in (b'ready\nexchange',b'exchangeready\n'),result
    individual=source.replace(prefix,'            await write writer within 2000 milliseconds\n            await accept server within 2000 milliseconds')
    assert test(fresh(individual))==b'exchange'
    print('PASS',cc,'combined DNS, process, accept and write plus individual waits')
