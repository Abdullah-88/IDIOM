"""Prove progress on a second connection before satisfying the first read."""
import json,os,select,socket,subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
base=(root/'examples/r76/streams.idiom').read_text()
with tempfile.TemporaryDirectory() as td:
    src=Path(td)/'net.idiom'
    c=src.with_suffix('.c')
    report=src.with_suffix('.json')
    binary=src.with_suffix('')
    for host,address in [('127.0.0.1','0'),('::1','"[::1]:0"')]:
        src.write_text(base.replace('listen at 0','listen at '+address))
        sp.run([exe,'semantic','--resource-cfg-check',src,report],check=True,timeout=20)
        jobs=json.loads(report.read_text())['stream_tasks']
        assert len(jobs)==4 and jobs[0]['start']<jobs[1]['start']<jobs[0]['end']<jobs[1]['end']
        assert jobs[3]['operation']=='cancel'
        sp.run([exe,'emit','--ownership-required',src,c],check=True,timeout=20)
        sp.run([os.getenv('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',root/'bootstrap/user_runtime','-O1',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',c,'-o',binary],check=True,timeout=90)
        for deadline in (False,False,True):
            with sp.Popen([binary],stdout=sp.PIPE) as proc:
                try:
                    assert select.select([proc.stdout],[],[],5)[0]
                    port=int(proc.stdout.readline())
                    with socket.create_connection((host,port),timeout=9) as first,socket.create_connection((host,port),timeout=9) as second:
                        assert second.recv(5,socket.MSG_WAITALL)==b'ready'
                        if not deadline:
                            first.sendall(b'J')
                            second.sendall(b'P')
                        assert first.recv(32)==b''
                        assert second.recv(32)==b''
                    assert proc.wait(timeout=7)==0
                    assert proc.stdout.read()==(b'caught\n' if deadline else b'74\n80\n0\n0\n0\n')
                finally:
                    if proc.poll() is None:proc.kill()
        print('PASS',host,'overlapping streams, progress before reply, selective cancellation and timeout recovery with ASan/UBSan')
    for old,new in [('into second','into first'),('cancel task skipped','cancel task writer'),
                    ('await task writer','await task reader'),('await task another','await task skipped'),
                    ('show await task reader','show read resource close at first'),('cancel task skipped','cancel task taking skipped'),
                    ('create reader of type task handle','create reader'),('await task writer','cancel task missing')]:
        src.write_text(base.replace(old,new))
        c.write_bytes(b'prior output')
        p=sp.run([exe,'emit',src,c],capture_output=True,timeout=15)
        assert p.returncode==2 and c.read_bytes()==b'prior output',(old,new,p.stderr)
    print('PASS eight invalid stream lifetimes, operations and syntax forms')
