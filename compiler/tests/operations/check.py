from pathlib import Path
import os,sys,tempfile,subprocess
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/'case.idiom'
    out=Path(d)/'result.c'
    def emit(code,valid):
        src.write_text(code)
        out.write_text('KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=20)
        assert p.returncode==(0 if valid else 2) and (out.read_text()=='KEEP')!=valid,(code,p.stderr)
    for name,want in [('examples/r70/operations',b''),('examples/r70/messages',b'42\n0\n'),('examples/r70/cancellation',b''),('tests/r61/matrix',b'42\n'),('tests/r60/text','مرحبا\n6\nمرحبا\n6\n'.encode()),('tests/r61/list',b'[6]\n[6, 7]\n[6]\n[6, 7]\n')]:
        got=subprocess.check_output([exe,'run',root/(name+'.idiom')],timeout=25)
        assert want is None or got==want,(name,got)
        print('PASS',name,got,flush=True)
    def check(name,changes):
        code=(root/(name+'.idiom')).read_text()
        emit(code,True)
        for a,b in changes:
            assert a in code,a
            emit(code.replace(a,b,1),False)
            print('reject',b,flush=True)
    check('examples/r70/operations',[(x,y) for x,variants in [('receive from messages',['show receive from messages','show receive channel messages','receive channel messages','show  receive  from messages']),('join task worker',['show join task worker','show join task taking worker','join task taking worker','show   join task worker'])] for y in variants])
    check('examples/r70/messages',[(k+' of type '+t,k) for k,t in [('message','integer'),('status','integer'),('messages','channel of integer'),('worker','task handle'),('outgoing','channel of integer'),('produce','action')]]+[('message of type integer','message of type string'),('status of type integer','status of type boolean')])
    check('examples/r70/loops',[(k+' of type '+t,k) for k,t in [('i','integer'),('number','integer'),('numbers','list of integer')]])
    check('tests/r61/matrix',[('payload of type Inner','payload'),('amount of type integer','amount'),('amount of type integer','amount of type boolean')])
    check('examples/recovery/actions',[('failure of type Problem','failure'),('message of type string','message')])
    check('tests/e1_e5_r17/optional_pattern',[('value of type integer','value')])
    check('tests/numeric/loops',[('index idx of type integer','index idx'),('index idx of type integer','index idx of type string')])
    check('examples/s04positive/05_generic_identity',[('identity of type integer taking','identity taking'),('identity of type integer taking','identity of type boolean taking')])
    check('examples/positive/08_functions',[('giving back integer ',''),('number of type integer','number')])
    check('examples/s04positive/08_generic_unwrap',[('of type Box of string','of type Box'),('build Box of string','build Box'),('property value of type T','property value')])
    check('tests/r61/server',[('stream of type TcpResource','stream'),('server of type TcpListener','server'),('peer of type TcpResource','peer')])
    check('tests/r68/records',[('view of type borrowed Details','view'),('property count of type integer','property count'),('graph of Message','graph')])
    check('tests/r50/cell-fixtures/scalar',[('owner of type resource Meter','owner'),('family Meter payload integer','family Meter')])
    check('tests/r60/text',[('collected1 of type string','collected1'),('collected1 of type string','collected1 of type integer')])
    check('tests/r61/list',[('collected1 of type list of integer','collected1'),('collected1 of type list of integer','collected1 of type string')])
    check('tests/r68/connect',[('client of type TcpResource','client'),('first of type task handle','first')])
    imported=root/'examples/r70/generic'
    (src.parent/'Values.idiom').write_bytes((imported/'Values.idiom').read_bytes())
    check('examples/r70/generic/main',[('identity of type integer taking','identity taking'),('identity of type integer taking','identity of type string taking')])
    for name in ['tests/r60/text','tests/r61/list']:
        import re
        code=(root/(name+'.idiom')).read_text()
        code=re.sub(r'create collected\d+ .*? set to receive from','receive from',code)
        src.write_text(re.sub(r'(?m)^ +show collected\d+\n','',code))
        assert subprocess.check_output([exe,'run',src],timeout=20)==b''
        print('PASS silent discard',name)
    handles=(root/'tests/e5e/handles.idiom').read_text()
    src.write_text(handles.replace('create collected1 of type integer set to join task second','join task second').replace('            show collected1\n',''))
    assert subprocess.check_output([exe,'run',src],timeout=20)==b'49\ntask cancelled\n'
    print('PASS silent calculation join')
    emit('module Wrong contains\n    routine main of type action implements\n        create n of type integer set to 5\n        create result of type integer set to receive from n\n        show result\n',False)
    check('examples/r70/operations',[('join task worker','join task worker\n            join task worker'),('receive from messages','receive from missing')])
