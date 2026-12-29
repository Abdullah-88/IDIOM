#!/usr/bin/env python3
"""Both archives may agree and still misrepresent copied source or permissions."""
import importlib.util,io,json,os,subprocess,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('verify',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
tar,deb,generated,out=map(Path,sys.argv[1:5]);rows=[]
def ck(name,f,accept):
 try:f();ok=accept
 except (ValueError,KeyError,tarfile.TarError) as e:ok=not accept;print(str(e),flush=True)
 rows.append({'case':name,'passed':ok});print(name,ok,flush=True)
ck('valid source binding and modes',lambda:v.verify(tar,deb,R,generated=generated),True)
with tempfile.TemporaryDirectory() as td:
 t=Path(td)
 for kind,target in [('copied-python','share/idiom/editor-python/idiom/json_derive.py'),('grammar','share/idiom/idiom.tmLanguage.json'),('non-executable-compiler','bin/idiom')]:
  root=t/kind;subprocess.run(['dpkg-deb','-R',str(deb),str(root)],check=True,stdout=subprocess.DEVNULL);usr=root/'usr';p=usr/target
  if kind=='non-executable-compiler':p.chmod(0o644)
  else:
   p.write_bytes(p.read_bytes()+b'\n');manifest=usr/v.DOC/'SHA256SUMS';m=v.read_manifest(manifest.read_bytes());m[target]=v.sha(p.read_bytes());manifest.write_text(''.join(f'{h}  {n}\n' for n,h in sorted(m.items())))
  a=t/(kind+'.tar.gz');b=t/(kind+'.deb')
  with tarfile.open(a,'w:gz') as f:
   for n in ('bin','share'):f.add(usr/n,arcname=n)
  subprocess.run(['dpkg-deb','--root-owner-group','-b',str(root),str(b)],check=True,stdout=subprocess.DEVNULL)
  ck('consistent pair rejects '+kind,lambda:v.verify(a,b,R,generated=generated),False)
out.write_text(json.dumps(rows,indent=2)+'\n');assert all(x['passed'] for x in rows)
