"""Host matrix for the R93 extensions, including static and PIE Linux binaries."""
import os,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cases={'tree':b'-1\n-1\n','dispose':b'2\nBB\n0\n0\n3\nAAA\n0\n-1\n66\n2\nBB\n0\n','difference':b'1\n2\n1\n2\n'}
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
modes={'size':['-Os','-fstack-protector-strong'],'debug':['-O0','-g'],'PIE':['-O2','-fPIE','-pie','-D_FORTIFY_SOURCE=2','-Wl,-z,relro,-z,now'],'static':['-O2','-static'],'ASan-UBSan':['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']}
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in cases.items():
        for i,exe in enumerate(sys.argv[1:]):
            sp.run([exe,'emit','--ownership-required',root/f'examples/r93/{name}.idiom',d/f'{i}.c'],check=True,timeout=45)
        assert (d/'0.c').read_bytes()==(d/'1.c').read_bytes()
        for cc in ('gcc','clang'):
            for mode,flags in modes.items():
                binary=d/'program'
                sp.run([cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',root/'bootstrap/user_runtime',d/'0.c','-lm','-o',binary],check=True,timeout=92)
                if mode=='static':assert b'INTERP' not in sp.check_output(['readelf','-l',binary])
                if mode=='PIE':assert b'DYN' in sp.check_output(['readelf','-h',binary])
                for j in range(10 if mode=='ASan-UBSan' else 1):
                    p=sp.run([binary,*(['/dev/zero','/dev/null'] if name=='tree' else ['1','2'])],env=env,capture_output=True,timeout=10)
                    assert not p.returncode and not p.stderr and p.stdout==expected,(name,cc,mode,p)
                print('PASS',name,cc,mode,j+1)
