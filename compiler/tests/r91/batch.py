"""Finite type change in explicit recursive specialization."""
from pathlib import Path
import os,sys,subprocess as sp,tempfile
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=root/'examples/r91/batch.idiom'
    for i,exe in enumerate(sys.argv[1:]):
        sp.run([exe,'emit','--ownership-required',src,d/f'{i}.c'],check=True,timeout=60)
    assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
    for cc in ('gcc','clang'):
        sp.run([cc,'-std=c99','-O1','-g','-no-pie','-fsanitize=address,undefined','-pthread','-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',d/'test'],timeout=100,check=True)
        for n in (0,1,2,3,5,16,255,256,257,1024):
            p=sp.run([d/'test']+['v']*n,env=env,capture_output=True,timeout=15)
            expected=[n]
            while expected[-1]>1:
                fan=2 if len(expected)%2 else 3
                expected.append((expected[-1]+fan-1)//fan)
            assert not p.returncode and not p.stderr and list(map(int,p.stdout.splitlines()))==expected,(n,p.stderr[:300])
        print('PASS',cc,'managed strings to alternating integer and boolean recursive specialization over ten widths')
