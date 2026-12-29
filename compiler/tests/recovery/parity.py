"""Reject legacy headers and calls in every migrated input accepted by the compiler."""
from pathlib import Path
import os,sys,subprocess,tempfile,re,json
exe=Path(sys.argv[1]).resolve()
root=Path(__file__).resolve().parents[2]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'unit.idiom'
    out=src.with_suffix('.c')
    def emit(data):
        src.write_bytes(data)
        out.write_bytes(b'KEEP')
        p=subprocess.run([exe,'emit',src,out],capture_output=True,timeout=30)
        assert p.returncode in (0,2) and (p.returncode==2)==(out.read_bytes()==b'KEEP'),(path,p)
        return p.returncode
    for path in sorted((root/'tests').rglob('*.idiom')):
        data=path.read_bytes()
        assert not re.search(rb'(?m)^ +(?:invoke\b|attempt scope protects)',data),path
        if not re.search(rb'(?m)^ +(?:perform |attempt\r?$)',data) or emit(data):continue
        for token,old in [(b'perform',b'invoke'),(b'attempt',b'attempt scope protects')]:
            legacy,count=re.subn(rb'(?m)^( +)'+token+rb'\b',rb'\1'+old,data)
            if count:
                rows.append(dict(path=str(path.relative_to(root)),token=token.decode(),count=count,rejected=emit(legacy)==2))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print('Rejected',sum(r['rejected'] for r in rows),'of',len(rows),'legacy mutations')
assert rows and all(r['rejected'] for r in rows)
