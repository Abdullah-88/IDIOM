"""Compare historical and current admission, emitted bytes, and failure atomicity."""
import re, hashlib, itertools, json, os, subprocess, sys, tempfile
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
    return p.returncode,hashlib.sha256(data).hexdigest() if not p.returncode else p.stderr.decode().strip()
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    unit=Path(tmp)/'test.idiom'
    for n,(category,src) in enumerate(cases()):
        unit.write_text(src)
        values=[evaluate(Path(arg).resolve(),unit,unit.with_suffix('.c')) for arg in sys.argv[2:]]
        changed=values[0]!=values[1]
        allowed=False
        if changed and values[0][0]==values[1][0]==2:
            # R82 maps the old unlocated resource fallback to typed
            # validation diagnostics. Exact admission and emitted C stay fixed.
            if values[0][1]!='IDIOM-S1|E6R-P001|0|0':raise AssertionError(values)
            m=re.fullmatch(r"IDIOM-S1[|](?:S0-T003|S0-T004|E6R-T001)[|]([1-9][0-9]*)[|]([1-9][0-9]*)",values[1][1])
            if m:
                line,column=map(int,m.groups())
                lines=src.splitlines()
                allowed=(line<=len(lines) and column<=len(lines[line-1]) and bool(lines[line-1][column-1:].strip()))
        passed=len(set(values[1:]))==1 and (not changed or allowed)
        rows.append(dict(id=n,category=category,baseline=values[0],results=values[1:],new_location=allowed,passed=passed))
Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n')
print("Resource differential",sum(r["passed"] for r in rows),len(rows),"admitted",sum(r["baseline"][0]==0 for r in rows),"new located diagnostics",sum(r["new_location"] for r in rows))
assert len(rows)==190 and all(r["passed"] for r in rows)
