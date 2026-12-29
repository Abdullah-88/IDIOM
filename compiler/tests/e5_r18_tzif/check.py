#!/usr/bin/env python3
"""Native recurring TZif conformance; Python is an independent fixture/oracle only."""
import argparse, datetime as dt, io, json, os, random, subprocess, time, zoneinfo
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--quick',action='store_true');p.add_argument('--case',default='');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];rows=[]
env=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=180);return q.returncode,q.stdout,q.stderr
def ck(n,b,detail=None):
 rows.append(dict(case=n,passed=bool(b),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if b else 'FAIL',detail if not b else '',flush=True)
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime']
tz=(R/'tests/e1_e5_r17/tzif.idiom').read_text();start=tz.index('        create mutable hexBuffer');end=tz.index('        create hexText',start);base=tz[:start];tail=tz[end:];tail=tail[:tail.index('                perform printOffset')];finish='            when absent of TzifWindow then\n                show "load failed"\n'
def epoch(y,m,d):return int(dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp())
def source(blob,lo,hi,queries):
 hx=blob.hex();return base+'        create mutable hexBuffer of type text buffer set to empty text buffer\n'+''.join(f'        append text "{hx[i:i+2048]}" into hexBuffer\n' for i in range(0,len(hx),2048))+tail.replace('1704067200 and 1735689600',f'{lo} and {hi}')+''.join(f'                perform printOffset taking win and {x}\n' for x in queries)+finish
rng=random.Random(1801);lo,hi=epoch(2050,1,1),epoch(2052,1,1)
def offset(z,x):
 if isinstance(z,str):
  os.environ["TZ"]=z;time.tzset();return time.localtime(x).tm_gmtoff//60
 return int(dt.datetime.fromtimestamp(x,z).utcoffset().total_seconds())//60
def query_points(z,lo,hi):
 xs={lo,hi-1,*(rng.randrange(lo,hi) for _ in range(24))}
 last=lo
 for x in range(lo+86400,hi,86400):
  if offset(z,last)!=offset(z,x):
   l,h=last,x
   while h-l>1:
    m=(l+h)//2
    if offset(z,m)==offset(z,last):l=m
    else:h=m
   xs.update([h-1,h,h+1])
  last=x
 return sorted(xs)
cases={};total=0
for name in ['America/New_York','Europe/Berlin','Australia/Sydney','Australia/Lord_Howe','Pacific/Auckland','America/Santiago','Europe/Dublin','Asia/Gaza','Asia/Baghdad','Asia/Kolkata','Etc/UTC']:
 blob=(Path('/usr/share/zoneinfo')/name).read_bytes();z=zoneinfo.ZoneInfo(name);xs=query_points(z,lo,hi);cases[name.replace('/','-')]=(source(blob,lo,hi,xs+[hi]),''.join(f'{offset(z,x)}\n' for x in xs)+'absent\n',len(xs));total+=len(xs)
# Splice explicit rules into a genuine New York table, preserving last offset.
ny=(Path('/usr/share/zoneinfo')/'America/New_York').read_bytes();prefix=ny[:ny.rfind(b'\n',0,-1)+1]
for name,rule in {'julian':'EST5EDT,J70/2,J300/2','zero-based':'EST5EDT,69/2,299/2','signed-clock':'EST5EDT,M3.2.0/-2,M10.5.0/26','explicit-offset':'EST5EDT4:30,M3.2.0/2,M10.5.0/2'}.items():
 blob=prefix+rule.encode()+b'\n';z=rule;xs=query_points(z,lo,hi);cases[name]=(source(blob,lo,hi,xs+[hi]),''.join(f'{offset(z,x)}\n' for x in xs)+'absent\n',len(xs));total+=len(xs)
# Jn ignores leap day; n counts it. Include 2052 and the 2100 non-leap century.
for name,rule in {'julian':'EST5EDT,J70/2,J300/2','zero-based':'EST5EDT,69/2,299/2'}.items():
 for y in (2052,2100):
  a1,b1=epoch(y,1,1),epoch(y+1,1,1);blob=prefix+rule.encode()+b'\n';xs=query_points(rule,a1,b1);cases[f'{name}-{y}']=(source(blob,a1,b1,xs+[b1]),''.join(f'{offset(rule,x)}\n' for x in xs)+'absent\n',len(xs));total+=len(xs)
# Include a window spanning the final explicit transition and generated years.
z=zoneinfo.ZoneInfo('America/New_York');a0,b0=epoch(2036,1,1),epoch(2040,1,1);xs=query_points(z,a0,b0);cases['table-tail-seam']=(source(ny,a0,b0,xs+[b0]),''.join(f'{offset(z,x)}\n' for x in xs)+'absent\n',len(xs));total+=len(xs)
for name,rule in {'bad-month':'EST5EDT,M13.2.0,M11.1.0','bad-week':'EST5EDT,M3.0.0,M11.1.0','bad-weekday':'EST5EDT,M3.2.7,M11.1.0','bad-minute':'EST5EDT,M3.2.0/2:60,M11.1.0','bad-clock':'EST5EDT,M3.2.0/168,M11.1.0','trailing':'EST5EDT,M3.2.0,M11.1.0junk','no-rules':'EST5EDT','wrong-seam':'EST6EDT,M3.2.0,M11.1.0','bad-julian':'EST5EDT,J0,J310','identical-offset':'EST5EDT5,M3.2.0,M11.1.0','coincident':'EST5EDT,M3.2.0/1,M3.2.0/2'}.items():
 cases[name]=(source(prefix+rule.encode()+b'\n',lo,hi,[lo]),'load failed\n',0)
cases['too-long']=(source(ny,epoch(2050,1,1),epoch(2700,1,1),[lo]),'load failed\n',0)
for name,(src,want,n) in cases.items():
 if a.case and name not in a.case.split(','):continue
 s=O/(name+'.idiom');s.write_text(src);c=O/(name+'.c');q=run(C,'emit',s,c);ck(name+'-emit',q[0]==0,q)
 if q[0]:continue
 if name=='America-New_York':
  strict=O/(name+'-strict.c');strict.write_text('KEEP\n');q=run(C,'emit','--ownership-required',s,strict);ck(name+'-strict',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 lanes=[('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])];lanes=lanes[:1] if a.quick else lanes
 for lane,cc,opts in lanes:
  b=O/(name+'-'+lane);q=run(cc,*flags,*opts,c,'-o',b);ck(name+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run(b);ck(name+'-'+lane+'-run',q==(0,want,''),{'observed':q,'expected':want,'oracle_inputs':n})
print(f'{sum(r["passed"] for r in rows)}/{len(rows)} checks; {sum(n for k,(_,_,n) in cases.items() if not a.case or k in a.case.split(chr(44)))} distinct oracle inputs',flush=True);raise SystemExit(not all(r['passed'] for r in rows))
