"""Check managed stream lifetime, cancellation, utf8 transfer, timeout and recovery."""
import os,subprocess as sp,socket,select,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
tool=root/'tools/stream-tasks.py'
base=(root/'examples/r74/stream.idiom').read_text()
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'net.idiom'
    for host,endpoint in [('127.0.0.1','0'),('::1','"[::1]:0"')]:
        src.write_text(base.replace('listen at 0','listen at '+endpoint))
        binary=src.with_suffix('')
        sp.run([sys.executable,tool,sys.argv[1],src,binary],check=True,timeout=45)
        for reply in (b'Z',b'',None):
            with sp.Popen([binary],stdout=sp.PIPE) as p:
                try:
                    assert select.select([p.stdout],[],[],5)[0]
                    port=int(p.stdout.readline())
                    with socket.create_connection((host,port),timeout=9) as sock:
                        payload='Hello بغداد'.encode()
                        assert sock.recv(len(payload),socket.MSG_WAITALL)==payload
                        if reply is not None:
                            sock.sendall(reply)
                            sock.shutdown(socket.SHUT_WR)
                        assert sock.recv(1)==b''
                    assert p.wait(timeout=5)==0
                    assert p.stdout.read()==(b'caught\n' if reply is None else (b'90' if reply else b'-1')+b'\n0\n0\n')
                finally:
                    if p.poll() is None:p.kill()
        binary.unlink()
        print('PASS',host,'text transfer, cancellation, EOF and timeout recovery')
    for literal in ('""','"{missing}"','"a\\b"','256'):
        src.write_text(base.replace('"Hello بغداد"',literal))
        assert sp.run([sys.executable,tool,sys.argv[1],src,binary],capture_output=True,timeout=15).returncode==2
        assert not binary.exists()
