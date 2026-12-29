#!/usr/bin/env python3
"""Compare changed active .idiom fixtures to immutable predecessor originals."""
import argparse,concurrent.futures,json,hashlib,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--parent-root',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=4);a=p.parse_args();root=Path(__file__).resolve().parents[2];parent_root=a.parent_root.resolve();parent=a.parent.resolve();compiler=a.compiler.resolve();cases=[]
for folder in ('tests','examples','stdlib','experiments'):
 for src in sorted((root/folder).rglob('*.idiom')):
  rel=src.relative_to(root);old=parent_root/rel
  if old.is_file() and old.read_bytes()!=src.read_bytes():cases.append(rel)
with tempfile.TemporaryDirectory(prefix='idiom-dialect-') as td:
 w=Path(td)
 def one(rel):
  d=w/hashlib.sha256(str(rel).encode()).hexdigest();d.mkdir();old=d/'old.c';new=d/'new.c';row={'case':str(rel),'pass':False}
  try:
   def emit(exe,src,out):return subprocess.run([exe,'emit',src,out],capture_output=True,timeout=90)
   r=emit(parent,parent_root/rel,old);q=emit(compiler,root/rel,new);row.update(parent_exit=r.returncode,candidate_exit=q.returncode)
   def diag(z):return z.stderr.split(b'|')[1].decode() if z.stderr.startswith(b'IDIOM-S1|') else z.stderr.decode(errors='replace')
   row.update(parent_diagnostic=diag(r),candidate_diagnostic=diag(q));row['pass']=r.returncode==q.returncode and r.stdout==q.stdout and diag(r)==diag(q)
   if r.returncode==q.returncode==0:
    row['c99_equal']=old.read_bytes()==new.read_bytes();row['pass']&=row['c99_equal']
  except Exception as e:row['error']=repr(e)
  return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:rows=list(pool.map(one,cases))
summary={'cases':len(rows),'passed':sum(r['pass'] for r in rows),'accepted':sum(r.get('candidate_exit')==0 for r in rows),'results':rows};a.output.write_text(json.dumps(summary,indent=2)+'\n');print({k:v for k,v in summary.items() if k!='results'});print('failures:',[r for r in rows if not r['pass']]);raise SystemExit(summary['cases']!=summary['passed'])
