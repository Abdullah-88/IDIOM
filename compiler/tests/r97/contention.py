import os,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r97'
exe,cc=sys.argv[1:]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    text=(src/'pool.idiom').read_text().split('            start worker')[0]
    for i in range(16):
        args='second and first' if i%2 else 'first and second'
        text+=f'            start worker as writer{i} taking {args}\n'
    unit=d/'program.idiom'
    unit.write_text(text)
    sp.run([exe,'emit','--ownership-required',unit,d/'unit.c'],check=True)
    env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    sp.run([cc,'-std=c99','-pthread','-I',root/'bootstrap/user_runtime','-O1','-no-pie','-fsanitize=address,undefined',d/'unit.c','-lm','-o',d/'program'],check=True)
    for n in [2,257,65536]:
        for j in range(10):
            assert sp.check_output([d/'program',str(n-1),'1',str(n)],env=env,timeout=10)==b'1\n2\n'*16
        bad=sp.run([d/'program',str(n),'1',str(n)],env=env,capture_output=True,timeout=10)
        assert bad.returncode==1 and not bad.stdout and b'aliased mutex' in bad.stderr,bad
    print('PASS 480 contending graph workers, opposite lock orders, 3 physical pool sizes and prelaunch alias rejection')
