from pathlib import Path
import tempfile,sys,subprocess as sp,shutil
root=Path(__file__).resolve().parents[2]
exe=sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for name in ('app','lib'):(d/name).mkdir()
    for name,f in [('app','main.idiom'),('lib','Values.idiom')]:shutil.copy(root/'examples/r70/generic'/f,d/name)
    m=d/'main.workspace'
    m.write_text('entry app/main.idiom\nroot app\ndependency values.workspace at version 1.2.3\n')
    dep=d/'values.workspace'
    dep.write_text('version 1.2.3\nroot lib\n')
    assert sp.check_output([exe,'workspace','run',m])==b'42\n'
    for version,ok in [('1.*',True),('1.2.*',True),('1.20.*',False),('1.2.3.*',False),('*',False)]:
        m.write_text('entry app/main.idiom\nroot app\ndependency values.workspace at version 1.2.3\ndependency values.workspace at version '+version+'\n')
        assert (sp.run([exe,'workspace','check',m],capture_output=True).returncode==0)==ok,version
    print('PASS dependency prefix checks on repeated imports')
    src=d/'fan.idiom'
    program=(root/'examples/r99/fan.idiom').read_text()
    for copies in (1,2):
        src.write_text(program.replace('start produce as writer','start produce as writer'+('\n            start produce as nextWriter after writer' if copies==2 else '')))
        app=d/'fan'
        sp.check_call([exe,'build',src,'-o',app])
        for n in (0,1,64,133):
            args=['item'+str(i) for i in range(n)]
            expected=''.join(((f'parent\n1\n{x}\n0\n'*2)+f'{x}\n0\n')*copies for x in args)
            out=sp.check_output([app,*args],timeout=30,text=True)
            assert out==expected,(n,out[:100],expected[:100])
        app.unlink()
    print('PASS managed fan-out and dependency remapping through 266 nodes')
    p=sp.run([sys.executable,root/'tools/step-r99.py',exe,root/'examples/r98/tree.idiom','/dev/null','/dev/zero'],input=b'watch root\nbreak 32\ncontinue\nprint root\nunwatch root\ncontinue\n',capture_output=True)
    assert not p.returncode and p.stderr.count(b"'root.archived': True")>=2 and b'root = unavailable' in p.stderr,p
    print('PASS record inspection and live debugger watches')
    expr=[sys.executable,root/'tools/expression99.py']
    bound=d/'expr.bin'
    sp.check_call([*expr,'export','(binding 0 plus 1) times 2',bound])
    bad=sp.run([*expr,'export','1 plus )',d/'bad'],capture_output=True)
    assert bad.returncode and b'1:8' in bad.stderr
    for n in (1,3):
        store=d/str(n)
        store.mkdir()
        sp.check_call([*expr,'generic',exe,bound,root/'examples/r99/choose.template',store,'observe',str(n)])
        sp.check_call([*expr,'borrow',exe,bound,root/'examples/r99/select.template',store/'borrow',str(n)])
        sp.check_call([exe,'resource-instantiate',root/'examples/r97/client.idiom',store,store/'generic','observe','observe:Owned=FileResource,Witness=FileResource'])
        sp.check_call([exe,'borrow-use',store/'borrow',root/'examples/r98/client.idiom','build',store/'reader'])
        for k in (4,5,8,9):
            args=['x']*k
            assert sp.check_output([store/'reader',*args])==(b'-1\n' if k>(n+1)*2 else b'0\n')
            assert sp.check_output([store/'generic',*args]).splitlines()[0]==(b'-1' if k==(n+1)*2 else b'0')
    for binding in ('9999','-1'):
        assert sp.run([*expr,'borrow',exe,bound,root/'examples/r99/select.template',d/'invalid',binding],capture_output=True).returncode
        assert not (d/'invalid').exists()
    print('PASS two binary bound specializations for generic bodies and borrow contracts')
    import os
    cc=sys.argv[2]
    sp.check_call([exe,'emit','--ownership-required',src,d/'fan.c'])
    sp.check_call([cc,'-std=c99','-O1','-pthread','-fsanitize=address,undefined','-no-pie','-I',root/'bootstrap/user_runtime',d/'fan.c','-lm','-o',app])
    assert sp.check_output([app,*['item'+str(i) for i in range(133)]],text=True,timeout=30,
        env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))==expected
    print('PASS sanitized fan-out crossing four batch boundaries')
    for broken in ('for each','for each arguments','interleaved for each argument'):
        src.write_text(program.replace('for each argument',broken))
        assert sp.run([exe,'check',src],capture_output=True).returncode>0
    print('PASS malformed fan-out declarations rejected')
    sys.path.insert(0,str(root/'editor'))
    import idiom_lsp
    for suffix,bad in [('for each arguments','arguments'),('for each',''),('interleaved for each argument','for')]:
        text=program.replace('for each argument',suffix)
        row=next(i for i,line in enumerate(text.splitlines()) if 'graph of Node' in line)
        line=text.splitlines()[row]
        col=line.index(bad) if bad else len(line)
        error=idiom_lsp.check(exe,text,None,{},'file:///fan.idiom')[0]
        assert error['code']=='E6C-GRAPH099' and error['range']==idiom_lsp.span(row,col,col+len(bad)),error
    print('PASS editor diagnostics on malformed, missing and surplus graph tokens')
