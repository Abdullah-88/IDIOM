#!/usr/bin/env python3
"""Benchmark trusted experimental separate-object builds; not a native release gate."""
import argparse, hashlib, json, os, statistics, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from idiom.e3d_separate import build
p=argparse.ArgumentParser(description=__doc__);p.add_argument('compiler',type=Path);p.add_argument('entry',type=Path);p.add_argument('output',type=Path);p.add_argument('--cc',choices=['gcc','clang'],default='gcc');p.add_argument('--repeats',type=int,default=3);a=p.parse_args()
if not 1<=a.repeats<=10:p.error('repeats must be 1–10')
compiler=a.compiler.resolve();entry=a.entry.resolve();rows=[];expected=None
# Alternate optimization levels each round. Fresh cache per pair, then warm reuse.
with tempfile.TemporaryDirectory(prefix='idiom-separate-profile-') as td:
 w=Path(td)
 for i in range(a.repeats):
  for level in ('0','2') if i%2==0 else ('2','0'):
   cache=w/f'cache-{i}-{level}'
   for mode in ('cold','warm'):
    dest=w/f'build-{i}-{level}-{mode}';start=time.perf_counter();r=build(compiler,entry,dest,cache,a.cc,False,level);elapsed=time.perf_counter()-start
    assert all(x['cache_hit']==(mode=='warm') for x in r['stages']),r
    result=subprocess.run([str(dest/'program')],capture_output=True,timeout=30)
    if result.returncode or result.stderr:raise RuntimeError('profile execution failed')
    digest=hashlib.sha256(result.stdout).hexdigest()
    if expected is not None and digest!=expected:raise RuntimeError('program output changed across lanes')
    expected=digest
    rows.append({'repetition':i,'optimization':level,'cache':mode,'wall_seconds':elapsed,'executable_bytes':(dest/'program').stat().st_size,'stage_count':len(r['stages'])})
medians=[{'optimization':level,'cache':mode,'median_wall_seconds':statistics.median(r['wall_seconds'] for r in rows if r['optimization']==level and r['cache']==mode)} for level in ('0','2') for mode in ('cold','warm')]
report={'scope':'experimental separate-object wall-clock benchmark including link, not native compiler frontend speedup; concurrent host load not controlled','compiler_sha256':hashlib.sha256(compiler.read_bytes()).hexdigest(),'entry_sha256':hashlib.sha256(entry.read_bytes()).hexdigest(),'cc':a.cc,'repeats':a.repeats,'stdout_sha256':expected,'samples':rows,'medians':medians}
with a.output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps(medians,indent=2))
