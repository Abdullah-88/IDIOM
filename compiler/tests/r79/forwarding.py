"""Compose permutations through the borrowed-result projection depth limit."""
from pathlib import Path
import tempfile,subprocess as sp,sys,json
root=Path(__file__).resolve().parents[2]
source=(root/'examples/r78/select.idiom').read_text()
prefix,main=source.split('    routine main')
def chain(depth):
    body=prefix
    name='chooseSecond'
    for j in range(1,depth):
        body+=f'''    routine forward{j} of type calculation taking leftArg of type borrowed FileResource and rightArg of type borrowed FileResource giving back borrowed FileResource implements
        give back {name} taking rightArg and leftArg
'''
        name=f'forward{j}'
    return body+'    routine main'+main.replace('chooseSecond taking',name+' taking').replace('close at leftFile','close at rightFile' if depth%2==0 else 'close at leftFile')
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'chain.idiom';out=unit.with_suffix('.json')
    for depth in [1,2,3,4,7,8,15,16,31,32,33]:
        for invalid in [False,True]:
            text=chain(depth)
            if invalid:text=text.replace('close at rightFile','close at leftFile') if depth%2==0 else text.replace('close at leftFile','close at rightFile')
            unit.write_text(text);out.write_text('keep')
            p=sp.run([sys.argv[1],'semantic','--resource-cfg-check',unit,out],timeout=60,capture_output=True)
            if invalid or depth>32:
                assert p.returncode==2 and out.read_text()=='keep',(depth,invalid,p.returncode,p.stderr)
            else:
                assert not p.returncode,(depth,p.stderr)
                ops=json.loads(out.read_text())['operations']
                assert [op['slot'] for op in ops if op['op']=='read']==[depth%2]
        print('PASS depth',depth)
