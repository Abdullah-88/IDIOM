"""Test concise recovery syntax, successful and failing actions, and malformed headers."""
import os,sys,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
demo=(root/'examples/recovery/attempt.idiom').read_text()
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'demo.idiom'
    out=src.with_suffix('.c')
    def check(text,want):
        src.write_text(text)
        p=subprocess.run([exe,'run',src],capture_output=True,timeout=15)
        if p.returncode or p.stdout!=want:raise RuntimeError((p.returncode,p.stderr[:200],p.stdout,text[:300]))
    for opener in ('attempt',):
        text=demo.replace('        attempt\n','        '+opener+'\n')
        check(text,b'Operation failed\n')
        check(text.replace('raise OperationFailure taking "Operation failed"','show "OK"'),b'OK\n')
        check(text.replace('show failure','show message from failure'),b'Operation failed\n')
        check(text.replace('of type string','of type integer').replace('"Operation failed"','42'),b'42\n')
        check(text.replace('of type string','of type boolean').replace('"Operation failed"','true'),b'true\n')
        print('PASS',opener,'success, raised text, integer, boolean and explicit field')
    check((root/'tests/e4b/basic.idiom').read_text(),b'start\ncaught\nend\n')
    check((root/'tests/r68/cancel.idiom').read_text(),b'')
    print('PASS perform and asynchronous resource cancellation')
    for bad in [demo.replace('attempt\n',h+'\n') for h in ['attempt scope protects','attempt protects','attempt scope','attempt operation protects','attempt then','resource','task']]+[demo.split('        recover')[0],demo.replace('perform operation','perform unknownOperation'),demo.replace('perform operation','perform operation extra'),demo.replace('perform operation','perform')]:
        src.write_text(bad)
        out.write_bytes(b'KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=15)
        if p.returncode!=2 or out.read_bytes()!=b'KEEP':raise RuntimeError((bad,p))
    print('PASS eleven malformed or incomplete programs, output preserved')
    actions=(root/'examples/recovery/actions.idiom').read_text()
    check(actions,b'Starting\nHello, Alice!\n5\nCannot divide by zero.\n')
    for name in ['beginWork','greet','divide']:
        src.write_text(actions.replace('perform '+name,'invoke '+name,1))
        out.write_bytes(b'KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=15)
        assert p.returncode==2 and out.read_bytes()==b'KEEP',(name,p)
    print('PASS perform with zero, one and multiple arguments and rejection of invoke')
    mod=root/'examples/recovery/modules'
    (src.parent/'Greetings.idiom').write_bytes((mod/'Greetings.idiom').read_bytes())
    qualified=(mod/'qualified.idiom').read_text()
    check(qualified,b'Hi\nAna\n')
    check(qualified.replace(' as G','').replace(' from G taking',' taking').replace('welcome from G\n','welcome\n'),b'Hi\nAna\n')
    src.write_text(qualified.replace('perform ','invoke '))
    out.write_bytes(b'KEEP')
    p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=15)
    assert p.returncode==2 and out.read_bytes()==b'KEEP'
    print('PASS qualified and direct imported actions, legacy rejection')
