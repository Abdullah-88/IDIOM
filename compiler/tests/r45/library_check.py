#!/usr/bin/env python3
"""Independent scalar, fractional timestamp and week date oracle."""
import datetime as dt,json,os,random,re,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rng=random.Random(45001);rows=[]
def run(*a):return subprocess.run(list(map(str,a)),env=E,capture_output=True,text=True,timeout=120)
def require(p):assert p.returncode==0,(p.args,p.stdout,p.stderr)
def check(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=None if ok else detail))
 if not ok:print('FAIL',name,repr(detail)[:500],flush=True)
samples=['',' ','-','+1','00','-00','01','-01','-0','0','1','1.0','1e0','1 2','1\u00a0','true','false',' true\n','falsex','True','null','"1"','[1]','{}','1\t','\n-42\r','9'*100,' '*65536+'1']+[str(n) for n in [-(2**63)-1,-2**63,-2**63+1,2**63-2,2**63-1,2**63,2**63+1]]+[str(rng.randrange(-2**63,2**63)) for _ in range(50)]
scalar=[]
for s in samples:
 t=s.strip(' \n\t\r');n='absent';b='absent'
 if len(s.encode())<=65536 and re.fullmatch(r'-?(0|[1-9][0-9]*)',t) and len(t)<=20 and -2**63<=int(t)<2**63:n=str(int(t))
 if t in ('true','false'):b=t
 scalar.append((s,n+'\n'+b+'\n'))
base=dt.datetime(1970,1,1);times=[]
for y in [1,4,100,400,1582,1900,1969,1970,1999,2000,2004,2015,2019,2020,2021,2024,2100,9999]:
 for m,d in [(1,1),(1,4),(2,28),(12,28),(12,31)]:times.append((dt.datetime(y,m,d,12,34,56),rng.choice(['','1','01','000000001','123456789','999999999']),0))
for _ in range(50):times.append((dt.datetime(rng.randint(2,9998),rng.randint(1,12),rng.randint(1,28),rng.randrange(24),rng.randrange(60),rng.randrange(60)),str(rng.randrange(10**9)).zfill(9)[:rng.randrange(1,10)],rng.choice([-1439,-330,-1,0,1,330,1439])))
times.extend([(dt.datetime(1969,12,31,23,59,59),'5',0),(base,'0',0),(dt.datetime(1,1,1),'000000001',0),(dt.datetime(9999,12,31,23,59,59),'999999999',0)])
calendar=[]
for local,f,offset in times:
 v=local-dt.timedelta(minutes=offset);off='Z' if not offset else ('-' if offset<0 else '+')+f'{abs(offset)//60:02d}:{abs(offset)%60:02d}';s=local.isoformat()+('.'+f if f else '')+off;n=int(f.ljust(9,'0') or '0');sec=(v-base).days*86400+(v-base).seconds;y,w,d=v.isocalendar();calendar.append((s,f'{sec}\n{n}\n{v.isoformat()}.{n:09d}Z\n{y:04d}-W{w:02d}-{d}\n'))
for s in ['','1970-01-01T00:00:00.Z','1970-01-01T00:00:00.1234567890Z','1970-01-01T00:00:00.1','1970-01-01T00:00:00.aZ','1970-01-01T00:00:00.1-00:00','1970-01-01T00:00:60.1Z','1900-02-29T00:00:00.1Z','0001-01-01T00:00:00.1+00:01','9999-12-31T23:59:59.1-00:01','1970-01-01T00:00:00.1+24:00','1970-01-01T00:00:00.1z','1970-01-01T00:00:00.1Zx','1970-01-01T00:00:00.,1Z']:calendar.append((s,'absent\n'))
for name,cases in [('scalar',scalar),('time',calendar)]:
 c=O/(name+'.c');ordinary=O/(name+'-ordinary.c');require(run(C,'emit','--ownership-required',R/'tests/r45'/f'{name}.idiom',c));require(run(C,'emit',R/'tests/r45'/f'{name}.idiom',ordinary));check(name+' emission parity',c.read_bytes()==ordinary.read_bytes())
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);require(run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
  for i,(s,want) in enumerate(cases):
   p=run(exe,s);check(f'{name}-{cc}-{i}',(p.returncode,p.stdout,p.stderr)==(0,want,''),(p.returncode,p.stdout[:200],p.stderr[:200],want))
  print(name,cc,len(cases),flush=True)
(O/'library-summary.json').write_text(json.dumps(dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows));raise SystemExit(not all(r['passed'] for r in rows))
