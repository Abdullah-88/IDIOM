#!/usr/bin/env python3
"""The verifier must reject mutually consistent altered/missing launchers."""
import importlib.util,json,subprocess,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('verify',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
a,b,gen,compiler,out=map(Path,sys.argv[1:6]);digest=v.sha(compiler.read_bytes());rows=[]
def verify(t,d):return v.verify(t,d,R,generated=gen,compiler_sha256=digest,require_complete_pins=True)
assert verify(a,b)['integrity']=='pass';rows.append(dict(case='complete original release',passed=True))
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 for name,kind in [('idiom-lsp','modified'),('idiom-interface-diff','modified'),('idiom-interface-invalidation','missing'),('idiom-json-derive','modified')]:
  d=root/name;subprocess.run(['dpkg-deb','-R',str(b),str(d)],check=True,stdout=subprocess.DEVNULL);usr=d/'usr';doc=usr/v.DOC;target=usr/'bin'/name
  if kind=='missing':target.unlink()
  else:target.write_bytes(target.read_bytes()+b'\n# substituted launcher\n')
  manifest=doc/'SHA256SUMS';manifest.write_text(''.join(f'{v.sha(p.read_bytes())}  {p.relative_to(usr).as_posix()}\n' for p in sorted(usr.rglob('*')) if p.is_file() and p!=manifest))
  t=root/(name+'.tar.gz');deb=root/(name+'.deb')
  with tarfile.open(t,'w:gz') as f:
   for n in ('bin','share'):f.add(usr/n,arcname=n)
  subprocess.run(['dpkg-deb','--root-owner-group','-b',str(d),str(deb)],check=True,stdout=subprocess.DEVNULL)
  try:verify(t,deb);row=dict(case=name+' '+kind,passed=False)
  except ValueError as e:row=dict(case=name+' '+kind,passed='generated launcher/source mismatch: '+name in str(e),diagnostic=str(e))
  rows.append(row);print(row,flush=True)
out.write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows),rows
