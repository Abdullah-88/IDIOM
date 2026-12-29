"""Cross emitted C with two host compilers and two optimization levels."""
import sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cases={'sections':b'1\n2\n0\n'*3,'selectors':b'0\n-1\n','preserve':b'0\n0\n',
       'interactive':b'missing process argument\n','managed':b'missing channel argument\n','address':b'127.0.0.1\n'}
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in cases.items():
        src=root/'examples/r82'/(name+'.idiom')
        for i,exe in enumerate(sys.argv[1:]):
            sp.run([exe,'emit','--ownership-required',src,d/f'{i}.c'],check=True)
        assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
        for cc in ['gcc','clang']:
            for opt in ['-O0','-O2']:
                sp.run([cc,'-std=c99',opt,'-pthread','-pedantic-errors','-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',d/'program'],check=True)
                assert sp.check_output([d/'program'],timeout=8)==expected
        print('PASS',name,'matching C, GCC and Clang O0/O2')
