#!/usr/bin/env python3
"""Exact source partition reconstruction and fail-closed integrity controls."""
import json,shutil,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2];out=Path(sys.argv[1]);rows=[]
def row(name,passed):rows.append({'case':name,'passed':bool(passed)});print(name,passed,flush=True)
def run(script,*args):return subprocess.run([str(script),*args],capture_output=True,timeout=30)
script=root/'tools/assemble-native-source.sh';raw=(root/'idiom/compiler.idiom').read_bytes()
q=run(script);row('exact-reconstruction',q.returncode==0 and q.stdout==raw and not q.stderr)
q=run(script,'--check');row('canonical-mirror',q.returncode==0 and not q.stdout and not q.stderr)
with tempfile.TemporaryDirectory() as d:
 w=Path(d);(w/'tools').mkdir();(w/'idiom').mkdir();shutil.copy2(script,w/'tools'/script.name);local=w/'tools'/script.name;parts=w/'idiom/source-parts';mirror=w/'idiom/compiler.idiom';mirror.write_bytes(raw)
 for label,change in [('changed-fragment','change'),('missing-fragment','missing'),('symlink-fragment','symlink'),('reordered-manifest','order'),('wrong-mirror','mirror'),('extra-checksum-entry','extra')]:
  if parts.exists():shutil.rmtree(parts)
  shutil.copytree(root/'idiom/source-parts',parts);mirror.write_bytes(raw);f=parts/'40-generics.part';manifest=parts/'SHA256SUMS'
  if change=='change':f.write_bytes(f.read_bytes()+b'\n')
  elif change=='missing':f.unlink()
  elif change=='symlink':f.unlink();f.symlink_to(root/'idiom/source-parts/40-generics.part')
  elif change=='order':manifest.write_text(''.join(reversed(manifest.read_text().splitlines(keepends=True))))
  elif change=='mirror':mirror.write_bytes(raw+b'\n')
  elif change=='extra':manifest.write_text(manifest.read_text()+manifest.read_text().splitlines(keepends=True)[0])
  q=run(local,'--check');row(label,q.returncode!=0)
out.write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)
