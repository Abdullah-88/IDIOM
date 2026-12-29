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
        assert p.returncode==2 and b'S0-P' in p.stderr and out.read_text()=='KEEP',(code,p)
    for name in ('r59/tasks','r60/text','e5d/tasks'):
        original=root/'tests'/(name+'.idiom')
        code=original.read_text()
        subprocess.run([exe,'emit',original,out],check=True,timeout=20)
        for new,old in [('join task ','join task taking '),('receive from ','receive channel ')]:
            if new in code:
                reject(code.replace(new,old,1))
                reject(code.replace(new,old.replace(' ','  '),1))
                print('PASS',name,old.strip(),'rejected')
    sample=root/'tests/r59/tasks.idiom'
    assert subprocess.check_output([exe,'run',sample],timeout=20)==b'41\n41\n'
    src.write_text('module Text contains\n    routine main of type action implements\n        -- join task taking a\n        show "receive channel q"\n')
    assert subprocess.check_output([exe,'run',src],timeout=20)==b'receive channel q\n'
    print('PASS runtime, comments and string literals')
