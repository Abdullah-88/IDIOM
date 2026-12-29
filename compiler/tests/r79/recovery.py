"""Live process rollback on a later failure with explicit argv."""
from pathlib import Path
import subprocess,sys,tempfile,os
root=Path(__file__).resolve().parents[2]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    text=(root/'examples/r79/process.idiom').read_text()
    text=text.replace('/bin/echo','/bin/sleep').replace('"first argument" and "second"','"30"')
    text=text.replace('            await process child\n','').replace('await process other','await process other\n            cancel process child')
    for i,(exe,expected) in enumerate([('/bin/false','child failed'),('/dev/null/bad','cannot start process'),('/bin/true','')]):
        src=d/'group.idiom'
        src.write_text(text.replace('/bin/false',exe))
        c=d/'group.c'
        binary=d/'group'
        subprocess.run([sys.argv[1],'emit','--ownership-required',src,c],check=True)
        subprocess.run([sys.argv[2],'-std=c99','-pthread','-I',root/'bootstrap/user_runtime','-O1','-fsanitize=address,undefined','-no-pie',c,'-lm','-o',binary],check=True)
        for k in range(10):
            p=subprocess.run([binary],env=env,capture_output=True,text=True,timeout=5)
            assert not p.returncode and not p.stderr and p.stdout.strip()==expected,(p.returncode,p.stdout,p.stderr)
    print('PASS 30 ASan/UBSan argv child cancellation and rollback runs')
