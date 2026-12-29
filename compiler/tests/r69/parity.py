"""Compare historical and current admission, emitted bytes, and failure atomicity."""
import hashlib, itertools, json, os, subprocess, sys, tempfile
from pathlib import Path
tests=Path(__file__).resolve().parents[1]
os.environ['IDIOM_RUNTIME_DIR']=str(tests.parent/'bootstrap/user_runtime')
base=(tests/'r65/mixed.idiom').read_text()+(tests/'r65/client.idiom').read_text().split('\n',1)[1]
recursive=(tests/'r61/mutual.idiom').read_text()
def cases():
    for x,y,z in itertools.product('abcd',repeat=3):
        yield 'owners',base.replace('a and 42 and b and c',f'{x} and 42 and {y} and {z}')
    for operand in ['0','42','negative 1','number of arguments','a','unknown','true','"text"','read resource byte at a','read resource close at a']:
        for suffix in ['',' plus 1',' minus 2',' times 3',' greater than 4',' is 0']:
            yield 'argument',base.replace('and 42 and',f'and {operand}{suffix} and')
            yield 'guard',recursive.replace('remaining greater than 0',operand.replace(' at a',' at owner')+suffix,1)
    for old,new in [('show amount','send 1 into leftFile'),('show amount','show read resource close at leftFile'),
                    ('show amount','show read resource byte at owned'),('show amount','show read resource byte at rightFile'),
                    ('show amount','show read resource close at owned'),('show amount','show read resource byte at amount')]:
        yield 'body',base.replace(old,new)
def evaluate(exe,unit,out):
    out.write_bytes(b'KEEP')
    p=subprocess.run([exe,'emit','--ownership-required',unit,out],capture_output=True,timeout=15)
    data=out.read_bytes()
    if p.returncode not in (0,2) or (p.returncode==2)!=(data==b'KEEP'):
        raise RuntimeError((exe,p.returncode,p.stderr[:200]))
    return p.returncode,hashlib.sha256(data if not p.returncode else p.stderr).hexdigest()
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'test.idiom'
    for n,(category,src) in enumerate(cases()):
        unit.write_text(src)
        values=[evaluate(Path(arg).resolve(),unit,unit.with_suffix('.c')) for arg in sys.argv[2:]]
        rows.append(dict(id=n,category=category,baseline=values[0],results=values[1:],passed=len(set(values))==1))
Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n')
print('Resource differential',sum(r['passed'] for r in rows),len(rows),'admitted',sum(r['baseline'][0]==0 for r in rows))
assert all(r['passed'] for r in rows)
