from pathlib import Path
import subprocess as sp,tempfile,sys,json,os
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
def call(*args,rc=0,data=None):
    p=sp.run([exe,*args],input=data,text=True,capture_output=True,timeout=150)
    assert p.returncode==rc,(args,p.returncode,p.stdout[:300],p.stderr[:300])
    return p.stdout,p.stderr
with tempfile.TemporaryDirectory() as d:
    os.chdir(d)
    src=root/'examples/r72'
    assert call('run',src/'map.idiom')[0]=='9\n0\n2\n1\n1\n'
    assert call('run',src/'measures.idiom')[0]=='3\n6\n'
    for arg in ['',' of type string']:
        Path('bad.idiom').write_text((src/'map.idiom').read_text().replace('putValue of type integer taking','putValue'+arg+' taking',1))
        call('check','bad.idiom',rc=2)
    print('PASS generic map, keyed sets, type enforcement and measures',flush=True)
    call('new','Demo')
    os.chdir('Demo')
    call('check');call('build');assert 'Hello' in call('run')[0]
    Path('tests').mkdir()
    Path('tests/math.test.idiom').write_bytes((root/'tests/e4c/suite.test.idiom').read_bytes())
    call('test');call('lint')
    p=Path('src/main.idiom')
    original=p.read_text()
    p.write_text(original.replace('show ','show    '))
    call('fmt','--check',rc=1)
    call('format');call('format','--check')
    p.write_text(original.replace('show "Hello, IDIOM"','create x set to 1'))
    assert 'explicitly' in call('diagnose',p,rc=2)[1]
    p.write_text(original)
    print('PASS new, build, check, run, test, lint, format, diagnostics',flush=True)
    Path('file\nname').write_bytes(b'abc')
    Path('link').symlink_to('file\nname')
    items={bytes.fromhex(h).decode():(kind,size) for kind,size,mtime,h in (line.split('\t') for line in call('files','.')[0].splitlines())}
    assert items['file\nname']==('file','3') and items['link'][0]=='link'
    assert call('data','fold',data='Straße E\u0301') [0]=='strasse é'
    Path('a.csv').write_text('x,y\n"one\ntwo",بغداد\n')
    assert json.loads(call('data','csv-jsonl','a.csv')[0])=={'x':'one\ntwo','y':'بغداد'}
    Path('a.csv').write_text('x,x\n1,2\n')
    call('data','csv-jsonl','a.csv',rc=2)
    assert json.loads(call('capture','2','/bin/echo','a;echo b')[0])['stdout']=='a;echo b\n'
    assert json.loads(call('capture','.1','/bin/sleep','4',rc=124)[0])['cancelled']
    print('PASS native directory metadata, Unicode, streaming CSV and capture timeout',flush=True)
    call('build',src/'range.idiom','-o','range')
    for raw,want in [('{"upper":9,"lower":-2}','{"lower":-2,"upper":9}'),('{}','Invalid range'),('{"lower":9,"upper":2}','Invalid range'),('{"lower":true,"upper":2}','Invalid range')]:
        assert sp.check_output(['./range',raw],text=True,timeout=10).strip()==want
    print('PASS typed JSON range')
