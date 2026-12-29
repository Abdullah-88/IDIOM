#!/usr/bin/env python3
"""Replay frozen historical diagnostic-order inputs; compare exact protocol and no invalid publication.
No emitted C comparison to historical oracle: later runtime headers deliberately differ.
"""
import argparse,json,os,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from idiom.diagnostic_screen import cases
from test_oracle.stage1.bootstrap_reference import compile_bytes,Rejection
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();P=a.parent.resolve();O=a.output.resolve()
def test(pair):
 name,raw=pair
 try:compile_bytes(raw);want=(0,'','')
 except Rejection as e:want=(2,'',e.diagnostic().decode())
 with tempfile.TemporaryDirectory() as d:
  w=Path(d);src=w/'input.idiom';src.write_bytes(raw);out=w/'output.c'
  def probe(exe):
   out.write_text('KEEP\n');q=subprocess.run([exe,src,out],capture_output=True,text=True,timeout=30);return [q.returncode,q.stdout,q.stderr,(out.read_text()=='KEEP\n')]
  actual=probe(C);old=probe(P);target=list(want)+[want[0]!=0]
  return dict(case=name,expected=target,candidate=actual,parent=old,oracle_pass=actual==target,baseline_parity=actual==old)
rows=[]
with ThreadPoolExecutor(max_workers=4) as pool:
 for r in pool.map(test,cases()):
  rows.append(r)
  if len(rows)%100==0:print(len(rows),sum(x['oracle_pass'] for x in rows),sum(x['baseline_parity'] for x in rows),flush=True)
O.write_text(json.dumps(rows,indent=2)+'\n');print('total',len(rows),'oracle',sum(x['oracle_pass'] for x in rows),'baseline parity',sum(x['baseline_parity'] for x in rows),flush=True)
raise SystemExit(not all(r['oracle_pass'] and r['baseline_parity'] for r in rows))
