#!/usr/bin/env python3
"""Independent lexical and calendar differential cases for bounded R44 APIs."""
import datetime as dt,json,os,random,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[];rng=random.Random(44001)
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=120)
def require(p):assert p.returncode==0,(p.args,p.stdout,p.stderr)
def check(name,ok,detail=None):
 rows.append(dict(name=name,passed=bool(ok),detail=detail if not ok else None))
 if not ok:print('FAIL',name,repr(detail)[:500],flush=True)
pairs=[('null','null'),('true','true'),('  -0  ','-0'),('1.2300E+07','1.2300E+07'),(' [1, 2, null] ','[1,2,null]'),('{"a" : true, "a": "x y"}','{"a":true,"a":"x y"}'),('"\\uD83D\\uDE00"','"\\uD83D\\uDE00"'),('"😀 مرحبا"','"😀 مرحبا"'),('"a\\t b"','"a\\t b"')]
arrays=[];objects=[]
def quote(s):return '"'+''.join('\\u%04x'%ord(c) if ord(c)<32 else '\\'+c if c in '\\"' else c for c in s)+'"'
keys=['','x','x','a b','a"b','a\\b','é','😀','\t\n','\x01']
for _ in range(40):
 a,b,c=[rng.choice(pairs) for i in range(3)];arrays.append(((a[0],b[0],c[0]),'['+','.join([a[1],b[1],c[1]])+']\n[]\n'))
 k,l=rng.choice(keys),rng.choice(keys);objects.append(((k,l,a[0],b[0]),'{'+quote(k)+':'+a[1]+','+quote(l)+':'+b[1]+'}\n{}\nabsent\n'))
for bad in ['', ' ', '1 2','[1,]','{ "a": }','01','"\\q"','nullx','1e','[','"unterminated']:
 arrays.append(((bad,'0','null'),'absent\n[]\n'));objects.append((('a','b','0',bad),'absent\n{}\nabsent\n'))
for depth in [31,32,33]:
 v='['*depth+'0'+']'*depth;arrays.append(((v,'0','0'),('['+v+',0,0]' if depth<=31 else 'absent')+'\n[]\n'));objects.append((('a','b',v,'0'),('{"a":'+v+',"b":0}' if depth<=31 else 'absent')+'\n{}\nabsent\n'))
for n in [65521,65523,65524,65528,65530,65534,65535]:
 v='"'+'a'*n+'"';a='['+v+',0,0]';b='{"a":'+v+',"b":0}';arrays.append(((v,'0','0'),(a if len(a)<=65536 else 'absent')+'\n[]\n'));objects.append((('a','b',v,'0'),(b if len(b)<=65536 else 'absent')+'\n{}\nabsent\n'))
for n in [10920,10921,65535]:
 k='\x01'*n;v='{'+quote(k)+':0,"":null}';objects.append(((k,'','0','null'),(v if len(v)<=65536 and len(k)<=65534 else 'absent')+'\n{}\nabsent\n'))
calendar=[]
for y in [1,4,100,400,1582,1900,1969,1970,2000,2024,2100,9999]:
 for m,d in [(1,1),(2,28),(3,1),(12,31)]:
  x=dt.datetime(y,m,d,23,59,59);calendar.append(((x.isoformat()+'Z',),f'{x.timetuple().tm_yday}\n{x.isoweekday()}\n{y:04d}-{x.timetuple().tm_yday:03d}\n'))
for _ in range(40):
 x=dt.datetime(rng.randint(1,9999),rng.randint(1,12),rng.randint(1,28),rng.randint(0,23),rng.randint(0,59),rng.randint(0,59));calendar.append(((x.isoformat()+'Z',),f'{x.timetuple().tm_yday}\n{x.isoweekday()}\n{x.year:04d}-{x.timetuple().tm_yday:03d}\n'))
for s in ['1900-02-29T00:00:00Z','2024-04-31T00:00:00Z','0000-01-01T00:00:00Z','9999-12-31T23:59:59-00:01','1970-01-01T00:00:00-00:00','2024-02-29T24:00:00Z']:
 calendar.append(((s,),'absent\n'))
for f,cases in [('array',arrays),('object',objects),('calendar',calendar)]:
 c=O/(f+'.c');ordinary=O/(f+'-ordinary.c');require(run(C,'emit','--ownership-required',R/'tests/r44_quickwins'/f'{f}.idiom',c));require(run(C,'emit',R/'tests/r44_quickwins'/f'{f}.idiom',ordinary));check(f+' ownership emission parity',c.read_bytes()==ordinary.read_bytes())
 for cc,opts in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(f+'-'+cc);require(run(cc,'-std=c99','-pedantic-errors','-pthread',*opts,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
  for i,(args,want) in enumerate(cases):
   p=run(exe,*args);check(f'{f}-{cc}-{i}',(p.returncode,p.stdout,p.stderr)==(0,want,''),(p.returncode,p.stdout[:200],p.stderr[:200],want[:200]))
  print(f,cc,len(cases),flush=True)
(O/'library-summary.json').write_text(json.dumps(dict(total=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
