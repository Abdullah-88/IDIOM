from pathlib import Path
import os,sys,subprocess,tempfile,socket,runpy,json
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
rt=root/'bootstrap/user_runtime'
os.environ.update(IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args,status=0):
    r=subprocess.run(args,capture_output=True,timeout=30)
    assert r.returncode==status,(args,r.stderr[:600],r.stdout[:200])
    return r.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'test.idiom'
    reset=here/'reset.idiom'
    assert run(exe,'run',reset)==b'yes\n'
    print('PASS finite reset')
    for replacement in ['Branch of integer','list of Branch of list of T']:
        src.write_text(reset.read_text().replace('list of Branch of integer',replacement,1))
        run(exe,'emit',src,d/'invalid.c',status=2)
        print('PASS invalid layout',replacement)
    for family,sig in [('TcpListener','LL'),('TcpResource','SS'),('FileResource','FF')]:
        store=d/family
        store.mkdir()
        run(exe,'resource-pack',here/'identity.idiom',store,'identity','--type='+family)
        assert (store/'identity.r60').read_text().splitlines()[0].split()[-1]==sig
        print('PASS specialization',family)
    run(exe,'resource-pack',here/'identity.idiom',d,'identity','--type=integer',status=3)
    print('PASS reject invalid family')
    client=(here.parent/'r61/client.idiom').read_text()
    src.write_text(client[:client.index('            create nextFile')]+'''            create nextFile of type FileResource set to identity taking original
            show read resource byte at nextFile
'''+client[client.index('        recover'):])
    run(exe,'resource-link',src,d/'FileResource',d/'client','identity')
    assert run(d/'client')==b'-1\n'
    print('PASS specialized file client')
    run(exe,'build',here/'server.idiom','-o',d/'server')
    for _ in range(5):
        with subprocess.Popen([d/'server'],stdout=subprocess.PIPE) as proc:
            port=int(proc.stdout.readline())
            with socket.create_connection(('::1',port),timeout=5) as peer:
                peer.sendall(b'A')
                assert peer.recv(1)==b'Z'
            out=proc.communicate(timeout=5)[0]
            assert out==b'65\n0\n0\n' and proc.returncode==0
    print('PASS IPv6 listener')
    for endpoint in ['[::]:0','[::1]:65536','[::1]:-1']:
        src.write_text((here/'server.idiom').read_text().replace('[::1]:0',endpoint))
        assert run(exe,'run',src)==b'caught\n'
        print('PASS rejected endpoint',endpoint)
    provider=here/'inspectFile.idiom'
    client=here/'client.idiom'
    run(exe,'resource-pack',provider,d,'inspectFile')
    assert (d/'inspectFile.r60').read_text().splitlines()[0].split()[-1]=='AB'
    run(exe,'resource-link',client,d,d/'borrow','inspectFile')
    assert run(d/'borrow')==b'0\n0\n0\n'
    print('PASS two independently linked borrows and caller close')
    whole=provider.read_text()+client.read_text().split('\n',1)[1]
    src.write_text(whole)
    assert run(exe,'run','--ownership-required',src)==b'0\n0\n0\n'
    run(exe,'semantic','--ownership-required',src,d/'plan.json')
    proof=json.loads((d/'plan.json').read_text())
    verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
    verify(proof)
    print('PASS borrowed plan replay')
    import copy
    for label in ['consume','mask','mode']:
        broken=copy.deepcopy(proof)
        op=next(o for o in broken['operations'] if o['op']=='lend')
        if label=='consume':op['op']='consume'
        if label=='mask':op['after']='0000000000000000'
        if label=='mode':broken['routines'][op['callee']]['parameters']='I'
        try:verify(broken)
        except ValueError:pass
        else:raise AssertionError(label)
        print('PASS reject altered '+label)

    for name,case in [
        ('callee close',whole.replace('byte at stream','close at stream')),
        ('callee transfer',whole.replace('show read resource byte at stream','give back stream')),
        ('use after close',whole.replace('close at source','close at source\n            perform inspectFile taking source')),
        ('exclusive upgrade',whole.replace('show read resource byte at stream','exclusive stream guarding\n            show read resource byte at stream')),
        ('scalar loan',whole.replace('borrowed FileResource','borrowed integer'))]:
        src.write_text(case)
        for mode in [[],['--ownership-required']]:
            dest=d/'reject.c'
            dest.write_text('KEEP')
            run(exe,'emit',*mode,src,dest,status=2)
            assert dest.read_text()=='KEEP'
        print('PASS reject',name)
    graphtool=root/'tools/build-graph.py'
    def build_graph(text,name,status=0):
        src.write_text(text)
        dest=d/name
        run(sys.executable,graphtool,exe,src,dest,status=status)
        assert dest.exists()==(status==0)
        return dest
    graph=(here/'graph.idiom').read_text()
    g=build_graph(graph,'graph')
    assert run(g)==b'42\n' and run(g,'a','b')==b'42\n42\n2\n'
    print('PASS runtime graph selection and dependencies')
    lists=(here/'lists.idiom').read_text()
    g=build_graph(lists,'lists')
    assert run(g)==b'[0]\n' and run(g,'a')==b'[1]\n[1]\n'
    print('PASS managed graph results')
    for label,case in [
        ('cycle',graph.replace('as first\n','as first after second\n')),
        ('unknown',graph.replace('after first and second','after absent')),
        ('duplicate',graph.replace('as second','as first')),
        ('guard',graph.replace('and second when number of arguments at least 1','and second'))]:
        build_graph(case,label,1)
        print('PASS reject graph',label)
    failed=graph.replace('        send 42','        if number of arguments greater than 0 then\n            raise TaskFailure taking "stop"\n        send 42')
    g=build_graph(failed,'fail')
    assert run(g,'a',status=1)==b''
    print('PASS graph failure suppresses publication')
    run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',rt,here/'async.c',rt/'idiom_shared_runtime.c','-o',d/'async')
    run(d/'async')
    print('PASS host nonblocking read, write, cancellation, ownership and EOF')
