"""Exercise overlapping requests and early unwind in emitted native code."""
from pathlib import Path
import os,subprocess as sp,sys,tempfile
root=Path(__file__).resolve().parents[2]
compiler=Path(sys.argv[1]).resolve()
runtime=root/'bootstrap/user_runtime'
source=(root/'examples/r78/async.idiom').read_text()
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    slow=d/'child'
    slow.write_text('#!/bin/sh\nexec /bin/sleep 20\n')
    slow.chmod(0o700)
    other='            create other of type ProcessHandle set to start process at "'+str(slow)+'"\n'
    source=source.replace('            create child',other+'            create child')
    source=source.replace('            show "completed"','            cancel process other\n            show "completed"')
    for name,body,expected in [
        ('success',source,'completed'),
        ('unwind',source.replace('/bin/true','/dev/null/missing'),'failed'),
        ('cancel',source.replace('await resolution','cancel resolution'),'completed')]:
        src=d/(name+'.idiom')
        obj=d/(name+'.c')
        exe=d/name
        src.write_text(body)
        sp.run([compiler,'emit','--ownership-required',src,obj],check=True)
        sp.run([sys.argv[2],'-std=c99','-O1','-g','-pthread','-no-pie','-fsanitize=address,undefined','-fno-omit-frame-pointer','-I',runtime,obj,'-lm','-o',exe],check=True)
        for k in range(8):
            p=sp.run([exe],capture_output=True,text=True,timeout=5,env=env)
            assert p.returncode==0 and p.stdout==expected+'\n' and not p.stderr,(p.returncode,p.stdout,p.stderr)
    print('PASS',sys.argv[2],'24 ASan/UBSan mixed DNS/process completion, cancellation and early unwind executions')
