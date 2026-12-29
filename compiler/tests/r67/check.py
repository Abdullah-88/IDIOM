"""R67 native graph and independent heterogeneous resource checks."""
import os,sys,subprocess,tempfile,socket,select
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
here=root/'tests/r67'
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    p=subprocess.run(args,capture_output=True,timeout=45)
    if p.returncode!=status:raise RuntimeError((args,p.returncode,p.stderr[:800]))
    return p
with tempfile.TemporaryDirectory() as temp:
    d=Path(temp)
    text=here/'text.idiom'
    assert run(exe,'run',text).stdout==b'first\nsecond\n'
    assert run(exe,'run',text,'--','a').stdout==b'first\nsecond\n'*2
    print('PASS text graph multi-send')
    src=d/'source.idiom'
    src.write_text(text.read_text().replace('        send "first"', '        if number of arguments greater than 0 then\n            raise TaskFailure taking "stop"\n        send "first"'))
    run(exe,'build',src,'-o',d/'fail')
    result=run(d/'fail','x',status=1)
    assert not result.stdout and b'TaskFailure[alpha] source.idiom:9: stop' in result.stderr,result.stderr
    print('PASS graph issue source line and suppressed publication')
    src.write_text((root/'tests/r64/lists.idiom').read_text().replace('        send values into outgoing','        send values into outgoing\n        append 9 into values\n        send values into outgoing'))
    assert run(exe,'run',src,'--','a').stdout==b'[1]\n[1, 9]\n'*2
    print('PASS managed list snapshots')
    tool=root/'tools/resource-template.py'
    blob=d/'observer.gt'
    run(sys.executable,tool,'export',here/'observe.idiom',blob)
    for types in ['TcpListener','TcpListener,TcpResource,FileResource,FileResource','TcpListener,,FileResource','TcpListener,integer,FileResource','TcpResource,TcpListener,FileResource']:
        run(sys.executable,tool,'specialize',exe,blob,d,types,status=1)
        assert not (d/'observe.r60').exists()
        print('PASS reject',types)
    run(sys.executable,tool,'specialize',exe,blob,d,'TcpListener,TcpResource,FileResource')
    assert (d/'observe.r60').read_text().splitlines()[0].endswith(' ATCF')
    run(exe,'resource-link',root/'tests/r65/server.idiom',d,d/'server','observe')
    with subprocess.Popen([d/'server'],stdout=subprocess.PIPE) as proc:
        try:
            assert select.select([proc.stdout],[],[],6)[0]
            port=int(proc.stdout.readline())
            with socket.create_connection(('::1',port),timeout=5) as peer:
                peer.sendall(b'A')
                assert peer.recv(1)==b'Z'
            assert proc.communicate(timeout=6)[0]==f'{port}\n65\n0\n0\n0\n'.encode()
            assert proc.returncode==0
        finally:
            if proc.poll() is None:proc.kill()
    print('PASS three-family template with independent IPv6 client')
    reset=(root/'tests/r64/reset.idiom').read_text()
    for prefix in ('optional ','list of optional ','optional list of ','optional optional '):
        for leaf in ('integer','string','boolean'):
            src.write_text(reset.replace('Branch of integer','Branch of '+prefix+leaf))
            assert run(exe,'run',src).stdout==b'yes\n'
            print('PASS recursive reset',prefix+leaf)
        src.write_text(reset.replace('Branch of integer','Branch of '+prefix+'T',1))
        out=d/'untouched.c'
        out.write_bytes(b'prior')
        assert b'S0-T012' in run(exe,'emit',src,out,status=2).stderr
        assert out.read_bytes()==b'prior'
        print('PASS reject expanding recursion',prefix)
    run(exe,'debug','--build',text,d/'debug')
    debug=d/'debug/program'
    lines=run('readelf','--debug-dump=decodedline',debug).stdout.splitlines()
    for line in (7,8):
        assert any(row.split()[:2]==[b'source.idiom',str(line).encode()] for row in lines),line
    assert run(debug,'x').stdout==b'first\nsecond\n'*2
    print('PASS DWARF node mapping and execution')
