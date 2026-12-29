#!/usr/bin/env python3
"""Mutually consistent packages cannot omit required installed input provenance."""
import importlib.util,json,subprocess,sys,tarfile,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('verify',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
a,b,gen,compiler,out=map(Path,sys.argv[1:6]);digest=v.sha(compiler.read_bytes());rows=[]
def verify(t,d):return v.verify(t,d,R,generated=gen,compiler_sha256=digest,require_complete_pins=True)
assert verify(a,b)['integrity']=='pass';rows.append(dict(case='complete original release',passed=True))
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 for kind,src,target in [('omit-library','stdlib/StdMath.idiom','share/idiom/stdlib/StdMath.idiom'),('omit-runtime','bootstrap/user_runtime/idiom_shared_runtime.h','share/idiom/runtime/idiom_shared_runtime.h'),('untracked-library',None,'share/idiom/stdlib/Untracked.idiom')]:
  d=root/kind;subprocess.run(['dpkg-deb','-R',str(b),str(d)],check=True,stdout=subprocess.DEVNULL);usr=d/'usr';doc=usr/v.DOC;inp=doc/'INPUT-SHA256SUMS';m=v.read_manifest(inp.read_bytes())
  if src:del m[src];(usr/target).unlink();inp.write_text(''.join(f'{h}  {n}\n' for n,h in sorted(m.items())))
  else:(usr/target).write_text('module Untracked contains\n');(usr/target).chmod(0o644)
  manifest=doc/'SHA256SUMS';manifest.write_text(''.join(f'{v.sha(p.read_bytes())}  {p.relative_to(usr).as_posix()}\n' for p in sorted(usr.rglob('*')) if p.is_file() and p!=manifest))
  t=root/(kind+'.tar.gz');deb=root/(kind+'.deb')
  with tarfile.open(t,'w:gz') as f:
   for n in ('bin','share'):f.add(usr/n,arcname=n)
  subprocess.run(['dpkg-deb','--root-owner-group','-b',str(d),str(deb)],check=True,stdout=subprocess.DEVNULL)
  try:verify(t,deb);row=dict(case=kind,passed=False)
  except ValueError as e:row=dict(case=kind,passed=('required source input missing' if src else 'installed input not mapped') in str(e),diagnostic=str(e))
  rows.append(row);print(row,flush=True)
out.write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows),rows
