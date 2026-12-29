"""Run both normal and exceptional programs under ASan and UBSan."""
from pathlib import Path
import tempfile,subprocess as sp,sys,os
base=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,expected in [('storage',b'1\n2\n'*32),('issues',b'stop\n'),('promote',b'-1\n'),('rollback',b'0\n0\n'),('timeout',b'process I/O timeout\n')]:
        f='promote' if name=='rollback' else name
        source=(base/'examples/r83'/(f+'.idiom')).read_text()
        if name=='storage':
            source=source.split('            start')[0]
            for i in range(32):
                pair=['first and second','second and first'][i%2]
                source+=f'            start worker as task{i} taking {pair}\n'
        if name=='rollback':source=source.replace('/dev/null','/dev/null/missing')
        unit=d/(name+'.idiom');unit.write_text(source)
        c=unit.with_suffix('.c');binary=d/name
        sp.run([exe,'emit','--ownership-required',unit,c],check=True,timeout=45)
        sp.run([cc,'-std=c99','-O1','-g','-pthread','-I',base/'bootstrap/user_runtime','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',c,'-lm','-o',binary],check=True)
        for i in range(10):
            p=sp.run([binary,'trigger'],timeout=15,capture_output=True,env=env)
            assert p.returncode==0 and p.stdout==expected and not p.stderr,(name,p)
        print('PASS',cc,'ASan UBSan',name,'10 runs')
