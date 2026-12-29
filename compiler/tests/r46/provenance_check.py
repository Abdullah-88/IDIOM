#!/usr/bin/env python3
"""Independent negative release-integrity fixtures (no archive extraction)."""
import importlib.util,io,json,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('verify',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
tar,deb,outer,generated=map(Path,sys.argv[1:5]);rows=[]
def ck(name,f,accept):
 try:f();ok=accept
 except (ValueError,KeyError,tarfile.TarError):ok=not accept
 rows.append({'name':name,'passed':ok});print('PASS' if ok else 'FAIL',name,flush=True)
ck('valid release',lambda:v.verify(tar,deb,R,outer,generated),True)
with tempfile.TemporaryDirectory() as td:
 t=Path(td);bad=t/'SHA256SUMS';bad.write_text(outer.read_text().replace(outer.read_text()[:64],'0'*64,1));ck('wrong external artifact pin',lambda:v.verify(tar,deb,R,bad,generated),False)
 for kind in ('tampered-payload','extra-file','duplicate-file','traversal','symlink'):
  p=t/(kind+'.tar.gz')
  with tarfile.open(tar,'r:gz') as src,tarfile.open(p,'w:gz') as dst:
   for m in src:
    if m.isfile():
     data=src.extractfile(m).read()
     if kind=='tampered-payload' and m.name=='bin/idiom':data=bytes([data[0]^1])+data[1:]
     dst.addfile(m,io.BytesIO(data))
    else:dst.addfile(m)
   if kind!='tampered-payload':
    name={'extra-file':'extra.txt','duplicate-file':'bin/idiom','traversal':'../escape','symlink':'badlink'}[kind];m=tarfile.TarInfo(name)
    if kind=='symlink':m.type=tarfile.SYMTYPE;m.linkname='bin/idiom';dst.addfile(m)
    else:m.size=1;dst.addfile(m,io.BytesIO(b'x'))
  ck(kind,lambda:v.verify(p,deb,R,generated=generated),False)
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};Path(sys.argv[5]).write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
