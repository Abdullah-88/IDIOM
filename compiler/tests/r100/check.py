"""R100 native acceptance, transactional recovery and rejection tests."""
import hashlib, os, subprocess as sp, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
examples=root/'examples/r100'
exe,cc=sys.argv[1:]
env=dict(os.environ,IDIOM_CC=cc,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args,fail=False):
    p=sp.run(args,env=env,capture_output=True,timeout=45)
    assert (p.returncode>0 if fail else p.returncode==0), (args[:3],p.returncode,p.stderr[:500])
    assert b'Sanitizer' not in p.stderr and b'runtime error:' not in p.stderr,p.stderr
    if fail:assert not p.stdout,p.stdout
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    def build(name):
        src=examples/(name+'.idiom')
        run(exe,'emit','--ownership-required',src,d/(name+'.c'))
        run(cc,'-std=c99','-pthread','-O1','-fsanitize=address,undefined','-no-pie','-I',root/'bootstrap/user_runtime',d/(name+'.c'),'-lm','-o',d/name)
        return d/name
    graph=build('graph')
    def packet(text):
        return ((f'parent\n1\n{text}\n0\n'*2)+f'{text}\n0\n').encode()
    assert not run(graph)
    assert run(graph,'2:tail','2:left',':root','0,1:final')==b''.join(map(packet,['root','left','tail','final']))
    n=257
    assert run(graph,','.join(map(str,range(1,n+1)))+':sink',*[f':{i}' for i in range(n)])==b''.join(packet(str(i)) for i in range(n))+packet('sink')
    for bad in ('1:self','0,0:duplicate','0,:missing','18446744073709551616:x','-1:x','2:x','0'):
        run(graph,':root',bad,fail=True)
    run(graph,':disconnected','2:a','1:b',fail=True)
    print('PASS 257-way runtime fan-in, forward edge, diamond, cycle and invalid edge rejection')
    tree=build('tree')
    path='/dev/null/missing'
    assert run(tree,path,'/dev/zero',path)==b'skipped\nskipped\ntrue\nfalse\n3\n1\n-1\n0\n0\n-1\n'
    assert run(tree,*[path]*64)==b'skipped\n'*64+b'true\nfailed\n'
    first=build('first')
    for i in range(8):
        output=run(first).splitlines()
        assert output in ([b'0',b'ready'],[b'1',b'ready']),output
    print('PASS isolated file failures, handler continuation, request readiness and subsequent drain')
    binary=d/'expr'
    run(sys.executable,root/'tools/expression99.py','export','(binding 0 plus 1) times 2',binary)
    code=binary.read_bytes()
    for k in (1,3):
        store=d/str(k)
        store.mkdir()
        specialize=[exe,'specialize-bound',binary,str(k),'--']
        run(*specialize,'resource-binary-template',root/'examples/r99/choose.template',store,'observe')
        run(*specialize,'borrow-export',root/'examples/r99/select.template',store/'choice')
        run(exe,'borrow-use',store/'choice',root/'examples/r98/client.idiom','build',store/'read')
        run(exe,'resource-instantiate',root/'examples/r97/client.idiom',store,store/'generic','observe','observe:Owned=FileResource,Witness=FileResource')
        for n in (4,5,8,9):
            args=['x']*n
            assert run(store/'read',*args)==(b'-1\n' if n>2*(k+1) else b'0\n')
            assert run(store/'generic',*args).splitlines()[0]==(b'-1' if n==2*(k+1) else b'0')
    for data,binding in [(code,'9999'),(code,'-1'),(code[:-1],'2'),(code+b'x','3')]+[(v+hashlib.sha256(v).digest(),'1') for v in (code[:-33]+b'\xff',code[:7]+b'\x02\x02\x02',code[:10]+code[7:10])]:
        binary.write_bytes(data)
        run(exe,'specialize-bound',binary,binding,'--','borrow-export',root/'examples/r99/select.template',d/'bad',fail=True)
        assert not (d/'bad').exists()
    print('PASS native expression specialization and malformed contract refusal')
    schedule=build('schedule')
    for n in (0,1,2,37,257,1024):
        levels=[n]
        while levels[-1]>1:
            step=(3,2,4)[(len(levels)-1)%3]
            levels.append((levels[-1]+step-1)//step)
        assert list(map(int,run(schedule,*['x']*n).splitlines()))==levels
    print('PASS managed strings and changing recursive integer and boolean stages')
    # A second acquisition fails after the initial append. No first append
    # from the failed iteration may survive into the outer list.
    text=(examples/'tree.idiom').read_text()
    start=text.index('                    create input')
    stop=text.index('                recover taking failure')
    block=text[start:stop]
    copy=block.replace('input','secondInput').replace('emptyNodes','moreNodes').replace('fallback','backup').replace('leaf','another')
    altered=text[:start]+block.replace('argument at index position','"/dev/null"')+copy+text[stop:]
    src=d/'partial.idiom'
    src.write_text(altered)
    run(exe,'emit','--ownership-required',src,d/'partial.c')
    run(cc,'-std=c99','-O1','-no-pie','-fsanitize=address,undefined','-I',root/'bootstrap/user_runtime',d/'partial.c','-o',d/'partial')
    assert run(d/'partial',path,'/dev/zero').splitlines()[:5]==[b'skipped',b'true',b'false',b'2',b'1']
    handler=next(i for i,s in enumerate(altered.splitlines(),1) if s.startswith('                recover'))
    p=sp.run([sys.executable,root/'tools/step-r100.py',exe,src,'/dev/zero',path],env=env,
             input=f'break {handler}\ncontinue\nlocals\ncontinue\n'.encode(),capture_output=True,timeout=30)
    assert p.returncode==0 and b"'nodes.length': 2" in p.stderr and b"'nodes.checkpoint': 2" in p.stderr,p
    print('PASS rollback after partial append and debugger verification of outer list restoration')
    sys.path.insert(0,str(root/'editor'))
    import idiom_lsp
    text=(examples/'graph.idiom').read_text().replace('by dependency','by dependencies')
    diag=idiom_lsp.check(exe,text,None,{},'file:///graph.idiom')[0]
    line=next(k for k,x in enumerate(text.splitlines()) if 'by dependencies' in x)
    pos=text.splitlines()[line].index('dependencies')
    assert diag['range']==idiom_lsp.span(line,pos,pos+12),diag
    print('PASS graph suffix diagnostic range')
    import shutil
    for part,filename in [('app','main.idiom'),('library','Values.idiom')]:
        (d/part).mkdir()
        shutil.copy(root/'examples/r70/generic'/filename,d/part)
    manifest=d/'project.workspace'
    (d/'lib.workspace').write_text('version 1.10.0\nroot library\n')
    for interval,accepted in [('[1.9.0,2.0.0)',True),('[1.10.0,1.10.1)',True),('[1.0.0,1.10.0)',False),('[1.0.0,1.9.0)',False),('[2.0.0,1.0.0)',False),('[1.00.0,2.0.0)',False),('[,)',False)]:
        manifest.write_text('entry app/main.idiom\nroot app\ndependency lib.workspace at version 1.*\ndependency lib.workspace at version '+interval+'\n')
        p=sp.run([exe,'workspace','check',manifest],env=env,capture_output=True)
        assert (p.returncode==0)==accepted,(interval,p)
    print('PASS native half-open dependency ranges, numeric ordering, repeated checks and malformed endpoints')
