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
    for name in ['provider','client']:
        run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-I',rt,'-c',here/(name+'.c'),'-o',d/(name+'.o'))
    run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',rt,d/'provider.o',d/'client.o',rt/'idiom_shared_runtime.c','-o',d/'batch')
    run(d/'batch')
    print('PASS independent borrow, alias rejection, rollback and cleanup')
    source=d/'test.idiom'
    original=(here.parent/'r61/mutual.idiom').read_text()
    nested=original.replace('                show read resource byte at owner','                borrow owner within\n                    show read resource byte at owner')
    source.write_text(nested)
    assert run(exe,'run','--ownership-required',source)==b'0\n'*4
    run(exe,'semantic','--ownership-required',source,d/'plan.json')
    verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
    verify(json.loads((d/'plan.json').read_text()))
    print('PASS nested shared loan and independent replay')
    client=(here.parent/'r60/socket.idiom').read_text()
    for family,host,address in [(socket.AF_INET,'127.0.0.1','127.0.0.1'),(socket.AF_INET6,'::1','[::1]')]:
        with socket.socket(family) as server:
            server.bind((host,0));server.listen();server.settimeout(5)
            source.write_text(client.replace('12345',f'"{address}:{server.getsockname()[1]}"'))
            (d/'peer').unlink(missing_ok=True)
            run(exe,'build',source,'-o',d/'peer')
            with subprocess.Popen([d/'peer'],stdout=subprocess.PIPE) as peer:
                with server.accept()[0] as s:
                    s.settimeout(5)
                    assert s.recv(1)==b'A'
                    s.sendall(b'Z')
                assert peer.communicate(timeout=6)[0]==b'90\n0\n' and peer.returncode==0
            print('PASS',host)
    for endpoint in ['[::1:80','::1:80','[localhost]:80','[::1]:65536']:
        source.write_text(client.replace('12345',f'"{endpoint}"'))
        assert run(exe,'run',source)==b'caught\n'
        print('PASS invalid',endpoint)
    for case in [nested.replace('show read resource byte','show read resource close'),nested.replace('                borrow owner within','                exclusive owner guarding'),client.replace('client of type TcpResource','client of type TcpListener'),client.replace('12345','client plus 1')]:
        source.write_text(case)
        dest=d/'bad.c'
        for flags in [[],['--ownership-required']]:
            dest.write_text('KEEP')
            run(exe,'emit',*flags,source,dest,status=2)
            assert dest.read_text()=='KEEP'
        print('PASS rejection and output preservation')
    lists=(here.parent/'r61/list.idiom').read_text().replace('        append n plus 1 into xs\n        send xs','        create mutable ys of type list of integer set to empty list of integer\n        append n plus 1 into ys\n        send ys')
    source.write_text(lists)
    assert run(exe,'run',source)==b'[6]\n[7]\n'*2
    print('PASS separate managed lists in overlapping scopes')
    source.write_text(lists.replace('mutable ys','mutable xs'))
    run(exe,'emit',source,d/'bad.c',status=2)
    print('PASS duplicate list rejection')
    run(os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',rt,here/'graph.c','-o',d/'graph')
    run(d/'graph')
    print('PASS host DAG, cycle and invalid edge rejection, 100 blocked sibling cancellations')
