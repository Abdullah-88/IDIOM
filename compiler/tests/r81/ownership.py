"""Derive expected admission independently from actual mutex and leaf identities."""
from pathlib import Path
import subprocess as sp,sys,tempfile,itertools,json
root=Path(__file__).resolve().parents[2]/'examples/r81'
exe=sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'unit.idiom';out=unit.with_suffix('.json')
    def admit(source,good):
        unit.write_text(source);out.write_bytes(b'original')
        p=sp.run([exe,'semantic','--resource-cfg-check',unit,out],timeout=30,capture_output=True)
        if good:
            assert p.returncode==0 and json.loads(out.read_text())['executable_admission'],(source[-250:],p.stderr)
        else:
            assert p.returncode==2 and out.read_bytes()==b'original',(source[-250:],p.stderr)
    source=(root/'critical.idiom').read_text().split('            start')[0]
    ids={'gate':None,'moved':0,'indexData':0,'entries':1,'totals':2,'unknown':None}
    for a,b in itertools.product(ids,repeat=2):
        admit(source+f'            start calculate as alpha taking {a} and {b}\n',
              None not in (ids[a],ids[b]) and ids[a]!=ids[b])
    print('PASS 36 ordered mutex pairs including moved, unknown and aliased handles')
    for count in [1,2,8,32,64,65]:
        params=' and '.join(f'guard{i} of type borrowed mutex' for i in range(count))
        locks=' '.join(f'under lock guard{i}' for i in range(count))
        decl=''.join(f'            create actual{i} of type mutex set to new mutex\n' for i in range(count))
        args=' and '.join(f'actual{i}' for i in reversed(range(count)))
        admit(f'''module Locks contains
    routine produce of type action taking outgoing of type channel of integer and {params} implements
        {locks}
            send 1 into outgoing
    routine main of type action implements
        graph
{decl}            start produce as first taking {args}
''',count<=64)
    print('PASS typed worker parameter and acquisition boundary')
    for width in [2,8,32,64]:
        fields=''.join(f'        property field{i} of type boolean\n' for i in range(width))
        init=''.join(f'            field{i} as true\n' for i in range(width))
        for a,b in itertools.product([0,width-1],repeat=2):
            admit(f'''module Nested contains
    blueprint Inner defines
{fields}    blueprint Outer defines
        property inside of type Inner
    routine produce of type action taking outgoing of type channel of Outer implements
        create data of type Inner set to build Inner providing
{init}        create mutable current of type Outer set to build Outer providing
            inside as data
        create flag of type boolean set to false
        create guard of type borrowed boolean set to field{a} from inside from current
        set field{b} from inside from current to flag
        send current into outgoing
    routine main of type action implements
        graph of Outer
            start produce as first
''',a!=b)
    print('PASS 16 nested field overlap checks through bit 63')
    selector=(root/'multiple.idiom').read_text()
    prefix=selector.split('            create selected')[0]
    suffix='        recover'+selector.split('        recover')[1]
    for n in [2,4,8,16]:
        body=''
        for i in range(n):
            pair='leftFile and rightFile' if i%2==0 else 'rightFile and leftFile'
            body+=f'            create view{i} of type borrowed FileResource set to chooseInput taking {pair}\n'
            body+=f'            show read resource byte at view{i}\n'
        unit.write_text(prefix+body+suffix)
        for args,expected in [([],'0\n-1\n'),(['--','x'],'-1\n0\n')]:
            assert sp.check_output([exe,'run',unit,*args],timeout=30,text=True)==expected*(n//2)
        for owner in ['leftFile','rightFile']:
            wrong=body.replace(f'            show read resource byte at view{n-1}\n',f'            show read resource close at {owner}\n            show read resource byte at view{n-1}\n')
            admit(prefix+wrong+suffix,False)
    print('PASS alternating borrowed calls through 16 sites and both last-use conflicts')
