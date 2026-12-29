from pathlib import Path
import os,sys,tempfile,subprocess
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/'case.idiom'
    out=Path(d)/'result.c'
    def reject(code):
        src.write_text(code)
        out.write_text('KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=20)
        assert p.returncode==2 and out.read_text()=='KEEP',(code,p)
    for name,target in [('r59/tasks','waiter'),('e5e/handles','pending'),('e5d/tasks','ticket'),('r68/cancel','first')]:
        original=root/'tests'/(name+'.idiom')
        code=original.read_text()
        subprocess.run([exe,'emit',original,out],check=True,timeout=20)
        key='cancel task '+target
        assert key in code
        for prefix in ('show cancel task taking ','cancel task taking ','show cancel task ','show  cancel  task  taking  ','create status of type integer set to cancel task taking '):
            reject(code.replace(key,prefix+target))
        print('PASS',name,'standalone and five rejection cases',flush=True)
    for name,want in [('examples/r70/cancellation',''),('examples/r70/loops','1 2 3 6 4 2 8 9'),('tests/r59/tasks','41 41'),('tests/r60/select',''),('tests/r70/ranges','1 4 9 16 10 7 4 1 0 10 15'),('examples/positive/49_nested_for','8')]:
        got=subprocess.check_output([exe,'run',root/(name+'.idiom')],timeout=25)
        assert got.decode().split()==want.split(),(name,got)
        print('PASS',name,want,flush=True)
    got=subprocess.check_output([exe,'run',root/'tests/e5e/handles.idiom'],timeout=25)
    assert got==b'49\n81\ntask cancelled\n',got
    print('PASS checked handles and silent cancellation')
