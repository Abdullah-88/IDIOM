"""R86 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r86'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],text=True,timeout=45,capture_output=True)
    assert p.returncode in ((2,3) if fail else (0,)),(args,p.returncode,p.stderr[:300])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'bad.idiom'
    out=d/'output'
    def reject(s):
        unit.write_text(s)
        out.write_bytes(b'keep')
        for args in ([],['--ownership-required']):
            run('emit',*args,unit,out,fail=True)
            assert out.read_bytes()==b'keep'
    import os
    f=src/'indexed.idiom'
    assert run('run',f,'--','x','y','z')=='1\n2\n1\n2\n'
    p=sp.run([exe,'run',f,'--','x'],capture_output=True,timeout=20)
    assert p.returncode and not p.stdout and b'alias' in p.stderr,p
    print('PASS runtime index overlap before worker launch')
    refs=src/'references.idiom'
    assert run('run',refs)=='0\n-1\n'
    reject(refs.read_text().replace('append witness','append stable'))
    reject(refs.read_text().replace('index 0','index 1'))
    print('PASS stored references, lifetime conflict and bounds')
    bundle=d/'debug'
    run('debug','--build',f,bundle)
    row=run('debug','--breakpoints',bundle).splitlines()[0].split(':')[-1]
    os.environ['PATH']=str(d)+os.pathsep+os.environ['PATH']
    for name in ('gdb','lldb'):
        stub=d/name
        stub.write_text('#!/bin/sh\necho "$@"\n')
        stub.chmod(0o755)
        cmd=run('debug','--'+name+'-at',bundle,row)
        assert 'source.idiom' in cmd and row in cmd and 'run' in cmd and '/program' in cmd,cmd
        run('debug','--'+name+'-at',bundle,'99999',fail=True)
    print('PASS debugger mapped launch arguments using stand-ins')
    reject((src/'snapshot.idiom').read_text().replace('index 1','index 2'))
    reject((src/'fields.idiom').read_text().replace('append true','append "true"'))
    print('PASS snapshot bounds and explicit payload types')
