"""Independent section, template and selector boundary oracles."""
from pathlib import Path
import tempfile,sys,subprocess as sp,json,itertools,hashlib
root=Path(__file__).resolve().parents[2]
exe=sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'example.idiom';out=d/'result'
    def check(src,success):
        unit.write_text(src)
        out.write_bytes(b'KEEP')
        p=sp.run([exe,'semantic','--resource-cfg-check',unit,out],timeout=30,capture_output=True)
        if success:
            assert p.returncode==0,(src[-300:],p.stderr)
            return json.loads(out.read_bytes())
        assert p.returncode==2 and out.read_bytes()==b'KEEP',(src[-300:],p.stderr)
    head='''module Sections contains
    routine work of type action taking sink of type channel of integer and one of type borrowed mutex and two of type borrowed mutex implements
'''
    tail='''    routine main of type action implements
        graph
            create alpha of type mutex set to new mutex
            create beta of type mutex set to new mutex
            create gamma of type mutex set to new mutex
            start work as first taking alpha and beta
            start work as second taking alpha and gamma
'''
    for a,b,c in itertools.product(['shared ',''],repeat=3):
        source=head+f'''        under {a}lock one
            send 1 into sink
        under {b}lock two
            send 2 into sink
        under {c}lock one
            send 3 into sink
'''+tail
        report=check(source,True)
        assert int(report['graph_nodes'][1]['dependencies'],16)==(0 if a and c else 1)
        check(source.replace('lock two','lock two under lock two'),False)
        check(source.replace('lock two','lock one'),False)
    print('PASS eight section mode combinations and sixteen duplicate or unused lock refusals')
    src=(root/'examples/r82/selectors.idiom').read_text()
    selector=src[src.index('    routine chooseInput'):src.index('    routine pickOther')]
    for count in [3,4,5]:
        test=src
        for k in range(2,count):
            name=f'chooseMore{k}'
            test=test.replace('    routine main',selector.replace('chooseInput',name).replace('greater than 0',f'is {k+1}')+'    routine main')
            test=test.replace('        recover',f'            create view{k} of type borrowed FileResource set to {name} taking leftFile and rightFile\n            show read resource byte at view{k}\n        recover')
        check(test,count<=4)
        if count<=4:
            for n in range(6):
                expected=[-1 if n else 0,0 if n==2 else -1]+[-1 if n==k+1 else 0 for k in range(2,count)]
                result=sp.check_output([exe,'run',unit,'--',*['x']*n],timeout=30)
                assert list(map(int,result.split()))==expected
    print('PASS independent selectors through four predicates, 12 runtime choices and fifth-selector refusal')
    store=d/'store';store.mkdir()
    source=root/'examples/r75/providers/identity.idiom'
    sp.run([exe,'resource-binary-template',source,store,'identity'],check=True)
    record=store/'identity.idt'
    body=record.read_bytes()[65:]
    header,ir=body.split(b'\n\n',1)
    assert ir==bytes([1,84,0,1])
    for broken in [b'',ir[:-1],ir+b'\x01',b'\xff',b'\x01T\x00\x02\xff',b'\x01T\x00\x05']:
        data=header+b'\n\n'+broken
        record.write_bytes(hashlib.sha256(data).hexdigest().encode()+b'\n'+data)
        p=sp.run([exe,'resource-contract',store,d/'bad.idsp','identity','identity:T=FileResource'],capture_output=True,timeout=10)
        assert p.returncode!=0 and not (d/'bad.idsp').exists(),broken
    print('PASS six malformed instruction streams with valid checksums refused before contract publication')
