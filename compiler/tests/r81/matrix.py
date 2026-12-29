"""Cross emitted C with two host compilers and two optimization levels."""
import sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cases={'critical':b'0\n'*3,'multiple':b'0\n-1\n','restore':b'-1\ndone\n',
       'duplex':b'missing process argument\n','failure':b'before\ntrue\n1\nbefore\nfalse\n1\nbefore\ntrue\n1\n'}
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in cases.items():
        src=root/'examples/r81'/(name+'.idiom')
        for i,exe in enumerate(sys.argv[1:]):
            sp.run([exe,'emit','--ownership-required',src,d/f'{i}.c'],check=True)
        assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
        for cc in ['gcc','clang']:
            for opt in ['-O0','-O2']:
                sp.run([cc,'-std=c99',opt,'-pthread','-pedantic-errors','-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',d/'program'],check=True)
                assert sp.check_output([d/'program'],timeout=8)==expected
        print('PASS',name,'matching C, GCC and Clang O0/O2')
