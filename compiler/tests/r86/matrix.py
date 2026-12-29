"""Host matrix for the R86 extensions, including static and PIE Linux binaries."""
import os,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cases={'references':b'0\n-1\n','indexed':b'1\n2\n1\n2\n'}
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
cases.update(fields=b'2\none\ntwo\n2\ntrue\nfalse\n',snapshot=b'parent\n1\none\n0\n'*2+b'parent\n2\none\n0\nparent\n1\none\n0\n')
modes={'debug':['-O0','-g'],'PIE':['-O2','-fPIE','-pie','-D_FORTIFY_SOURCE=2','-Wl,-z,relro,-z,now'],'static':['-O2','-static'],'ASan-UBSan':['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']}
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in cases.items():
        for i,exe in enumerate(sys.argv[1:]):
            sp.run([exe,'emit','--ownership-required',root/f'examples/r86/{name}.idiom',d/f'{i}.c'],check=True,timeout=45)
        assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
        for cc in ('gcc','clang'):
            for mode,flags in modes.items():
                binary=d/'program'
                sp.run([cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',binary],check=True,timeout=90)
                if mode=='static':assert b'INTERP' not in sp.check_output(['readelf','-l',binary])
                if mode=='PIE':assert b'DYN' in sp.check_output(['readelf','-h',binary])
                for j in range(10 if mode=='ASan-UBSan' else 1):
                    p=sp.run([binary,'one','two'],env=env,capture_output=True,timeout=10)
                    assert not p.returncode and not p.stderr and p.stdout==expected,(name,cc,mode,p)
                print('PASS',name,cc,mode,j+1)
