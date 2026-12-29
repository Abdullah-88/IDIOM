"""Exercise dynamic allocation, two concrete types, snapshots and optional traversal."""
import os,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=root/'examples/r87/tree.idiom'
    for i,exe in enumerate(sys.argv[1:]):
        sp.run([exe,'emit','--ownership-required',src,d/f'{i}.c'],check=True,timeout=45)
    assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
    for cc in ['gcc','clang']:
        sp.run([cc,'-std=c99','-O1','-g','-no-pie','-pthread','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',d/'test'],check=True,timeout=100)
        for n in [0,1,10,64,128,512]:
            p=sp.run([d/'test']+['apple']*n,capture_output=True,env=env,timeout=20)
            expected=f'{n+1}\n{3 if n else 2}\n1\n{"apple" if n else "empty"}\n1\n'.encode()
            assert not p.returncode and not p.stderr and p.stdout==expected,(n,p.stderr[:300],p.stdout[:100])
        print('PASS',cc,'dynamic generic trees, two types, optional path and snapshot isolation, 0 through 512 children')
