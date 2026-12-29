from pathlib import Path
import subprocess as sp,sys
root=Path(__file__).resolve().parents[2]
src=root/'examples/r87/nested.idiom'
exe=sys.argv[1]
cmd=[sys.executable,root/'tools/step-r92.py',exe,src,'leaf']
p=sp.run(cmd,input=b'break 9999\nbreak 19\ncontinue\nlocals\nprint texts[2]\nclear 19\nstep\ncontinue\n',capture_output=True,timeout=60)
assert p.returncode==0 and b'unmapped source row' in p.stderr,p
assert b'19  send childCopy' in p.stderr and b'20  send parent' in p.stderr,p.stderr
assert b"'leaf'" in p.stderr and b"'arguments': 1" in p.stderr,p.stderr
assert p.stdout==sp.check_output([exe,'run',src,'--','leaf'],timeout=45)
print('PASS variable inspection and live graph breakpoint, step, continue, clear and exact output')
import socket,tempfile
with tempfile.TemporaryDirectory() as tmp,socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    sock.listen()
    unit=Path(tmp)/'stop.idiom'
    unit.write_text((root/'examples/r89/cancel.idiom').read_text().replace('38587',str(sock.getsockname()[1])))
    p=sp.run(cmd[:3]+[unit,'00','ff'],capture_output=True,input=b'break 8\ncontinue\nlocals\nprint stream[1].exchange\nquit\n',timeout=35)
    assert b"'stream[1].state': 'open'" in p.stderr and b"'pending'" in p.stderr,p
    print('PASS stream state and pending exchange inspection')
with tempfile.TemporaryDirectory() as tmp,socket.socket() as sock:
    sock.bind(('127.0.0.1',0))
    sock.listen()
    sock.settimeout(30)
    unit=Path(tmp)/'stop.idiom'
    unit.write_text((root/'examples/r90/result.idiom').read_text().replace('38587',str(sock.getsockname()[1])))
    p=sp.Popen(cmd[:3]+[unit,'00','ff'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE)
    p.stdin.write(b'break 11\ncontinue\nlocals\nprint reply.hex\ncontinue\n')
    p.stdin.flush()
    with sock.accept()[0] as slow,sock.accept()[0] as fast:
        fast.sendall(b'A\0\xffB')
        out,err=p.communicate(timeout=30)
    assert not p.returncode and out==b'4\n255\nA\0\xffB' and b"'reply.length': '4'" in err and b"'4100ff42'" in err,(out,err)
    print('PASS ByteBuffer variable name, length, hex inspection and unchanged output')
unit=root/'tests/r61/mutual.idiom'
p=sp.run(cmd[:3]+[unit],input=b'break 3\ncontinue\nlocals\nclear 3\nbreak 11\ncontinue\nlocals\nclear 11\ncontinue\n',capture_output=True,timeout=60)
assert not p.returncode and b"'remaining': 3" in p.stderr and b"'remaining': 2" in p.stderr,p
assert p.stdout==sp.check_output([exe,'run',unit])
print('PASS named scalar inspection across mutually recursive resource frames')
p=sp.run(cmd[:3]+[root/'examples/r92/tree.idiom','/dev/null','/dev/zero'],input=b'locals\nprint root.children.length\ncontinue\n',capture_output=True,timeout=60)
assert p.returncode==0 and b"'root.children.length': 2" in p.stderr and p.stdout==b'-1\n-1\n',p
print('PASS file tree child count after repeated runtime moves')
