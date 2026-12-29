"""Exercise pipe backpressure, binary zeroes, cancellation and handler unwind."""
from pathlib import Path
import tempfile,subprocess as sp,sys,os
base=Path(__file__).resolve().parents[2]
source=(base/'examples/r80/stream.idiom').read_text()
retry=(base/'examples/r80/handler.idiom').read_text()
large=source.replace('/bin/echo','/usr/bin/head').replace('"received" and argument at index 0','"-c" and "262144" and "/dev/zero"')
cancel=source.replace('/bin/echo','/usr/bin/yes').replace(' and argument at index 0','').replace('await process worker','cancel process worker')
fail=retry.replace('/bin/echo','/bin/false')
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name,program,output,rc in [('large',large,b'started\n'+bytes(262144),0),('cancel',cancel,b'started\n',0),('recovery',retry,b'fallback\ndone\n',0),('second-failure',fail,b'',1)]:
        src=d/(name+'.idiom')
        src.write_text(program)
        c=src.with_suffix('.c')
        exe=d/name
        sp.run([sys.argv[1],'emit','--ownership-required',src,c],check=True)
        sp.run([sys.argv[2],'-std=c99','-O1','-g','-pthread','-I',base/'bootstrap/user_runtime','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie',c,'-lm','-o',exe],check=True)
        for k in range(8):
            p=sp.run([exe],env=env,timeout=6,capture_output=True)
            assert p.returncode==rc and p.stdout==output and p.stderr==(b'child failed\n' if rc else b''),(name,p.returncode,len(p.stdout),p.stderr)
        print('PASS',name,'8 ASan/UBSan executions')
