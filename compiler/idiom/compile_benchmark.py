"""Receipt-bound native emission benchmark; never executes generated programs."""
from __future__ import annotations
import argparse, json, os, statistics, subprocess, tempfile, time, sys
from pathlib import Path
from .__main__ import ROOT, select, sha, cap

def measure(build,cc,paths,repeats):
    if not 1<=repeats<=20:raise ValueError('repeats must be 1..20')
    exe,_=select(build,cc);rows=[]
    with tempfile.TemporaryDirectory() as w:
        for src in paths:
            src=src.resolve();source_hash=sha(src);times=[];hashes=[]
            for i in range(repeats+1):
                out=Path(w)/f'{i}.c';start=time.perf_counter();p=subprocess.run([str(exe),'emit',str(src),str(out)],capture_output=True,timeout=60,preexec_fn=cap);elapsed=time.perf_counter()-start
                if p.returncode or p.stderr or p.stdout or not out.is_file():raise RuntimeError(f'benchmark failed {src}: {p.stderr!r}')
                hashes.append(sha(out));out.unlink()
                if i:times.append(elapsed)
            if sha(src)!=source_hash or len(set(hashes))!=1:raise RuntimeError('nonrepeatable source or emission')
            rows.append({'source':str(src),'source_sha256':source_hash,'emission_sha256':hashes[0],'seconds':times,'median_seconds':statistics.median(times)})
    return {'schema':1,'compiler_sha256':sha(exe),'cc':cc,'repeats':repeats,'scope':'wall-clock native emission; one excluded warmup; no generated program execution','rows':rows}

def compare(old,new,ratio):
    if old['schema']!=1 or new['schema']!=1 or old['cc']!=new['cc'] or not 1<=ratio<=100:raise ValueError('incompatible reports or ratio')
    a={r['source_sha256']:r for r in old['rows']};b={r['source_sha256']:r for r in new['rows']}
    if len(a)!=len(old['rows']) or len(b)!=len(new['rows']) or a.keys()!=b.keys():raise ValueError('different source inventories')
    rows=[]
    for h in sorted(a):
        x,y=a[h],b[h]
        if x['emission_sha256']!=y['emission_sha256'] or min(x['median_seconds'],y['median_seconds'])<=0:raise ValueError('emission or timing mismatch')
        r=y['median_seconds']/x['median_seconds'];rows.append({'source_sha256':h,'ratio':r,'passed':r<=ratio})
    return {'passed':all(r['passed'] for r in rows),'maximum_ratio':ratio,'rows':rows}

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True);m=s.add_parser('measure');m.add_argument('sources',nargs='+',type=Path);m.add_argument('--build',type=Path,default=ROOT/'build/native');m.add_argument('--cc',choices=['gcc','clang'],default='gcc');m.add_argument('--repeats',type=int,default=5);c=s.add_parser('compare');c.add_argument('old',type=Path);c.add_argument('new',type=Path);c.add_argument('--max-ratio',type=float,required=True);a=p.parse_args()
    try:r=measure(a.build,a.cc,a.sources,a.repeats) if a.action=='measure' else compare(json.loads(a.old.read_text()),json.loads(a.new.read_text()),a.max_ratio);print(json.dumps(r,sort_keys=True));return 0 if r.get('passed',True) else 1
    except (OSError,ValueError,RuntimeError,KeyError,subprocess.TimeoutExpired) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
