"""Check each formal position against the slot selected in the executable plan."""
from pathlib import Path
import json,subprocess,sys,tempfile
base=(Path(__file__).resolve().parents[2]/'examples/r78/select.idiom').read_text().splitlines()
def program(n,k):
    args=[f'file{i}' for i in range(n)]
    formals=' and '.join(f'owner{i} of type borrowed FileResource' for i in range(n))
    return '\n'.join([base[0],f'    routine selectOwner of type calculation taking {formals} giving back borrowed FileResource implements',f'        give back owner{k}',*base[3:5],
         *(base[5].replace('leftFile',arg) for arg in args),
         '            create selected of type borrowed FileResource set to selectOwner taking '+' and '.join(args),
         f'            show read resource close at file{(k+1)%n}',*base[9:]])+'\n'
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'select.idiom'
    out=unit.with_suffix('.json')
    for n in [3,8,16,32]:
        for k in range(n):
            code=program(n,k)
            unit.write_text(code)
            cmd=[sys.argv[1],'semantic','--resource-cfg-check',unit,out]
            p=subprocess.run(cmd,timeout=20,capture_output=True)
            assert p.returncode==0,(n,k,p.stderr)
            ops=json.loads(out.read_text())['operations']
            assert [(op['op'],op['slot']) for op in ops if op['op'] in ('view','read')]==[('view',k),('read',k)],(n,k)
            unit.write_text(code.replace(f'close at file{(k+1)%n}',f'close at file{k}'))
            out.write_text('KEEP')
            p=subprocess.run(cmd,timeout=20,capture_output=True)
            assert p.returncode==2 and out.read_text()=='KEEP',(n,k,p.stderr)
        print('PASS all origins and invalid owner closures for arity',n)
