"""Recreate pinned historical sources and compare candidate against the supplied baseline."""
import hashlib,json,sys,tempfile,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parents[2]
matrix=root/'tests/cases/matrix'
def decl(n,c):
    f={'valid_branch':'branches','valid_mutable':'assign'}.get(c,c)
    return (matrix/'matrix_inputs'/(f+'.idiom')).read_text().split('module Flow contains\n')[1].split('    routine main')[0].replace('routine f of','routine '+n+' of')
def test(row):
    a,b,v,pos=row['case'].split('|')
    defs=[decl('f',a),decl('g',b)]
    defs.insert(int(pos),'    routine main of type action implements\n        '+('show 1' if v=='valid' else 'show absent')+'\n')
    source=('module Flow contains\n'+''.join(defs)).encode()
    assert hashlib.sha256(source).hexdigest()==row['source_sha256']
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'case.idiom';src.write_bytes(source);dest=Path(td)/'out.c'
        def probe(exe):
            dest.write_text('KEEP')
            z=subprocess.run([exe,src,dest],capture_output=True,timeout=30)
            return [z.returncode,z.stdout.decode(),z.stderr.decode(),dest.read_bytes()==b'KEEP']
        old,new=map(probe,sys.argv[1:3])
        return dict(row,passed=old==new and new[0] in (0,2) and new[3]==bool(new[0]),baseline=old,candidate=new)
with ThreadPoolExecutor(max_workers=4) as pool:
    rows=list(pool.map(test,json.loads((matrix/'matrix_expected.json').read_text())))
Path(sys.argv[3]).write_text(json.dumps(rows,indent=2)+'\n')
print(sum(x['passed'] for x in rows),len(rows))
raise SystemExit(not all(x['passed'] for x in rows))
