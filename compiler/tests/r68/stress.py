"""Instrument emitted C and exercise successful, cancelled and recovered paths."""
import os,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
rt=root/'bootstrap/user_runtime'
cc=os.getenv('IDIOM_CC','gcc')
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),
                  UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in [('locks',(b'0\n0\n',b'1\n1\n1\n')),('recover',(b'ready\n',b'stopped\n')),('cancel',(b'',b''))]:
        c=d/(name+'.c')
        binary=d/name
        subprocess.run([exe,'emit','--ownership-required',here/(name+'.idiom'),c],check=True,timeout=20)
        subprocess.run([cc,'-std=c99','-O1','-pthread','-I',rt,'-fsanitize=address,undefined',
                       '-fno-omit-frame-pointer','-no-pie',c,'-o',binary],check=True,timeout=60)
        for i in range(50):
            args=['x'] if i%2 else []
            output=subprocess.check_output([binary,*args],timeout=6)
            if output!=expected[i%2]:raise ValueError((name,i,output))
        print('PASS',cc,name,50,'executions')
