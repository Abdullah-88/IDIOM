from pathlib import Path
import subprocess as sp,sys,os,tempfile
root=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
examples=root/'examples/r101'
env=dict(os.environ,IDIOM_CC=cc,CC=cc,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def inspect(source,commands,*args):
    p=sp.run([sys.executable,root/'tools/step-r101.py',exe,examples/source,*args],env=env,input=commands,capture_output=True,timeout=60)
    assert p.returncode==0,p
    return p.stderr
values=inspect('channel.idiom',b'break 8\nbreak 10\ncontinue\nlocals\ncontinue\nlocals\ncontinue\n')
assert all(label in values for label in (b"'inbox.length': 1",b"'inbox.length': 0",b"'result': 42",b"'inbox.capacity': 2")),values
values=inspect('recovery.idiom',b'break 23\nbreak 37\ncontinue\nlocals\ncontinue\nlocals\ncontinue\n','/dev/zero','/dev/null/missing')
assert all(label in values for label in (b"'nodes.checkpoint': 1",b"'nodes.checkpoint': 2",b"'secondIndex': 1")),values
print('PASS debugger channel depth, capacity, typed result and independent handler checkpoint state')
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    sp.run([exe,'emit','--ownership-required',examples/'levels.idiom',d/'unit.c'],env=env,check=True,timeout=90)
    sp.run([cc,'-std=c99','-O1','-pthread','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'unit.c','-o',d/'app','-lm'],check=True,timeout=120)
    for n in (0,1,2,3,7,11,64,257,512):
        got=sp.check_output([d/'app']+['item']*n,env=env,timeout=30)
        widths=[n]
        while widths[-1]>1:
            step=2 if len(widths)%2 else 3
            widths.append((widths[-1]+step-1)//step)
        assert list(map(int,got.splitlines()))==[n+1,n+2,2,n+2]+widths,got
print('PASS generic tree-index transform, persistent depth truncation and type-changing scheduled recursion')
