"""Verify native record snapshots across argument counts and optimized builds."""
from pathlib import Path
import os,subprocess,tempfile,sys
root=Path(__file__).resolve().parents[2]
rt=root/'bootstrap/user_runtime'
cc=os.environ.get('IDIOM_CC','gcc')
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'records.c'
    binary=unit.with_suffix('')
    subprocess.run([Path(sys.argv[1]).resolve(),'emit','--ownership-required',root/'tests/r68/records.idiom',unit],check=True)
    for opt in ['-O1','-O2','-O3','-Os']:
        flags=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'] if opt=='-O1' else []
        subprocess.run([cc,'-std=c99','-I',rt,opt,'-pthread',*flags,unit,'-o',binary],check=True)
        for i in range(50):
            n=i%10
            expected=f'ready\n{n}\n{n+1}\nready\n{n}\n{n+10}\n'.encode()*(2 if n else 1)
            got=subprocess.check_output([binary,*(['x']*n)],timeout=5)
            if got!=expected:raise ValueError((n,got))
        print('PASS',cc,opt,*flags,50,'native record runs')
