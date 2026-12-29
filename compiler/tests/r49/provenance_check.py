#!/usr/bin/env python3
"""Check independent compiler binding and exact metadata, even for matching archives."""
import importlib.util,json,subprocess,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('verify',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
tar,deb,generated,compiler,out=map(Path,sys.argv[1:6]);digest=v.sha(compiler.read_bytes());rows=[]
def ck(name,fn,expected):
 try:fn();ok=expected
 except (ValueError,KeyError,tarfile.TarError) as e:ok=not expected;print(str(e),flush=True)
 rows.append({'case':name,'passed':ok});print(name,ok,flush=True)
def verify(a,b,**kw):return v.verify(a,b,R,generated=generated,compiler_sha256=digest,require_complete_pins=True,**kw)
ck('trusted binary and all pins',lambda:verify(tar,deb),True)
ck('wrong trusted binary',lambda:v.verify(tar,deb,R,generated=generated,compiler_sha256='0'*64,require_complete_pins=True),False)
ck('unavailable generated pins',lambda:v.verify(tar,deb,R,compiler_sha256=digest,require_complete_pins=True),False)
with tempfile.TemporaryDirectory() as td:
 t=Path(td)
 for kind in ('replaced-binary','duplicate-metadata'):
  root=t/kind;subprocess.run(['dpkg-deb','-R',str(deb),str(root)],check=True,stdout=subprocess.DEVNULL);usr=root/'usr';p=usr/'bin/idiom';metadata=usr/v.DOC/'BUILD-METADATA.txt';m=metadata.read_text()
  if kind=='replaced-binary':
   p.write_bytes(p.read_bytes()+b'\0');m=m.replace('executable-sha256: '+digest,'executable-sha256: '+v.sha(p.read_bytes()))
  else:m+='executable-sha256: '+digest+'\n'
  metadata.write_text(m);manifest=usr/v.DOC/'SHA256SUMS';d=v.read_manifest(manifest.read_bytes())
  for rel in ('bin/idiom',v.DOC+'BUILD-METADATA.txt'):d[rel]=v.sha((usr/rel).read_bytes())
  manifest.write_text(''.join(f'{h}  {n}\n' for n,h in sorted(d.items())))
  a=t/(kind+'.tar.gz');b=t/(kind+'.deb')
  with tarfile.open(a,'w:gz') as f:
   for n in ('bin','share'):f.add(usr/n,arcname=n)
  subprocess.run(['dpkg-deb','--root-owner-group','-b',str(root),str(b)],check=True,stdout=subprocess.DEVNULL)
  ck(kind+' fails even with matching manifests',lambda:verify(a,b),False)
out.write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)
