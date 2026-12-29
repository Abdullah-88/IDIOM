#!/usr/bin/env python3
import datetime as dt,random,subprocess,sys,os,json
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=120)
def require(p):assert p.returncode==0,(p.args,p.stderr)
base=dt.date(1970,1,1);rng=random.Random(46001);cases=[]
for v in [dt.date(y,m,d) for y in [1,4,100,400,1582,1900,1969,1970,1999,2000,2004,2015,2019,2020,2021,2024,2100,9999] for m,d in [(1,1),(1,4),(2,28),(12,28),(12,31)]]+[dt.date.fromordinal(rng.randrange(1,dt.date.max.toordinal()+1)) for _ in range(50)]:
 y,w,d=v.isocalendar();cases.extend([('ordinal',f'{v.year:04d}-{v.timetuple().tm_yday:03d}',v),('week',f'{y:04d}-W{w:02d}-{d}',v)])
for s in ['0000-001','1900-366','2000-367','2024-000','2024-00a','2024/001','2024-01','2024-001 ','','9999-366']:cases.append(('ordinal',s,None))
for s in ['0000-W01-1','2021-W53-1','2020-W54-1','2020-W00-1','2020-W01-0','2020-W01-8','2020-w01-1','2020-W01-1 ','9999-W52-6','9999-W52-7','2020-Wa1-1','']:cases.append(('week',s,None))
rows=[];c=O/'date.c';ordinary=O/'ordinary.c';require(run(C,'emit','--ownership-required',R/'tests/r46/date.idiom',c));require(run(C,'emit',R/'tests/r46/date.idiom',ordinary));assert c.read_bytes()==ordinary.read_bytes()
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;require(run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
 for mode,s,v in cases:
  expected='absent\n' if v is None else f'{(v-base).days*86400}\n';p=run(exe,mode,s);ok=(p.returncode,p.stdout,p.stderr)==(0,expected,'');rows.append({'backend':cc,'mode':mode,'input':s,'passed':ok})
  if not ok:print('FAIL',mode,s,p.stdout,p.stderr,expected,flush=True)
 print(cc,len(cases),flush=True)
(O/'date-summary.json').write_text(json.dumps({'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows},indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))
