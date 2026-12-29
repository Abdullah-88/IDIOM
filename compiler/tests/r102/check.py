import os,subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe,cc=sys.argv[1:]
os.chdir(root)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=0',UBSAN_OPTIONS='halt_on_error=1')
def run(*args,fail=False):
    r=sp.run(args,env=env,capture_output=True,timeout=30)
    assert (r.returncode>0 if fail else r.returncode==0),(args,r.stderr)
    if fail:assert b'IDIOM-S1|' in r.stderr+r.stdout,r.stderr
    return r.stdout
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    src=p/'unit.idiom'
    h=p/'native.h'
    types=['FileResource=0x17','SocketResource=4294967297']
    text=Path('examples/r102/lifetime.idiom').read_text()
    for op in ['is','is not','greater than','less than','at most','at least']:
        src.write_text(text.replace('greater than',op))
        run(exe,'export-lifetime',src,h,*types)
        ref=p/'ref.h'
        run(sys.executable,'tools/lifetime101.py',src,ref,*types)
        assert h.read_bytes()==ref.read_bytes()
        run(cc,'-std=c99','-pthread','-Iextensions','-Ibootstrap/user_runtime','-x','c','-fsyntax-only',h)
        ref.unlink();h.unlink()
    for bad in [text.replace('reader as backup','reader as peer'),text.replace('connection as peer','reader as first'),text+'    export unexpected\n',text.replace('as first','as missing'),text.replace('export selectPair','export wrong')]:
        src.write_text(bad)
        run(exe,'export-lifetime',src,h,*types,fail=True)
        assert not h.exists()
    print('PASS native mixed-family ILT1 parity for six comparisons and five refusals')
    text=Path('examples/r102/select.idiom').read_text()
    code=p/'app.c'
    src.write_text(text)
    run(exe,'emit','--ownership-required',src,code)
    run(cc,'-std=c99','-pthread','-Ibootstrap/user_runtime','-fsanitize=address,undefined','-no-pie',code,'-lm','-o',p/'app')
    assert run(p/'app').splitlines()[1:]==[b'42',b'77',b'ready']
    for bad in ['inbox and inbox','other and missing','inbox','inbox and other and']:
        src.write_text(text.replace('inbox and other',bad))
        run(exe,'check',src,fail=True)
    print('PASS source channel selection and four invalid lists')
    sys.path.insert(0,str(root/'editor'))
    import idiom_lsp
    for bad,token in [('inbox and inbox','inbox'),('inbox and missing','missing'),('inbox or other','or')]:
        invalid=text.replace('inbox and other',bad)
        error=idiom_lsp.check(exe,invalid,None,{},'file:///unit.idiom')[0]
        start=invalid.splitlines()[10].rindex(token)
        assert error['range']==idiom_lsp.span(10,start,start+len(token)),error
    print('PASS precise editor ranges for duplicate, unknown and malformed choices')
    cmd=[sys.executable,'tools/step-r101.py',exe,'examples/r102/select.idiom']
    trace=sp.run(cmd,input=b'break 14\ncontinue\nlocals\ncontinue\n',capture_output=True,timeout=30,env=dict(env,CC=cc,IDIOM_CC=cc))
    assert not trace.returncode and all(item in trace.stderr for item in (b"'result': 42",b"'second': 77",b"'other.capacity': 3")),trace.stderr
    print('PASS debugger inspection after two selected receives')
    src.write_text(Path('examples/r102/limit.idiom').read_text())
    tool=[sys.executable,'tools/branch102.py']
    archive=p/'archive'
    run(*tool,'compile',exe,src,archive)
    src.unlink()
    sys.path.insert(0,str(root/'tools'))
    import expression101
    for x,y in [(9,1),(2,8),(4,4)]:
        body=p/f'bound{x}'
        run(*tool,'bind',archive,body,str(x),str(y))
        assert expression101.specialize(body.read_bytes(),[])==abs(x-y)
        run(exe,'specialize-bound',body,'--','borrow-export','examples/r99/select.template',p/f'contract{x}')
    print('PASS source-free conditional specialization on both arms and equality')
    tree=Path('examples/r102/tree.idiom').read_text()
    for data,expected in [(tree,b'4\n3\n'),(tree.replace('append 0','append 1'),b'empty\n3\n'),(tree.replace('        append 0 into indices\n',''),b'2\n3\n')]:
        src.write_text(data)
        run(exe,'emit',src,code)
        run(cc,'-std=c99','-pthread','-Ibootstrap/user_runtime','-fsanitize=address,undefined','-no-pie',code,'-lm','-o',p/'tree')
        assert run(p/'tree')==expected
    print('PASS persistent tree replacement at root and depth two, invalid path and original preserved')
