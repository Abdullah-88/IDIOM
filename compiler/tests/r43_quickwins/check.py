#!/usr/bin/env python3
"""Independent lexical, preorder and civil-time oracles for R43 library APIs."""
import datetime as dt, json, os, random, subprocess, sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ, IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'), IDIOM_STDLIB_DIR=str(R/'stdlib'), ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=120)
def require(p):assert p.returncode==0,(p.args,p.returncode,p.stdout,p.stderr)
rng=random.Random(43001)
# Generate lexical fragments independently of the implementation; compact spelling
# is assembled from the same grammar before whitespace is inserted.
def ws():return rng.choice(['',' ','\t','\n','\r\n',' \t '])
def gen(depth,force=None):
 k=force or rng.choice(['scalar','array','object'] if depth else ['scalar'])
 if k=='scalar':
  t=rng.choice(['true','false','null','-0','-1.2300E+007','123456789012345678901234567890','0.000000000000001','"a b\\t \\""','"😀 مرحبا"','"\\uD83D\\uDE00"','"\\u0000"','"\\uD800"','""','"a\\\\b"']);return t,t,1,[]
 children=[gen(depth-1) for _ in range(rng.randrange(5))]; parts=[]; raw=[]; n=1;members=[]
 for s,t,count,_ in children:
  if k=='object':
   key=rng.choice(['"x"','"x"','"\\u0078"','"😀"','"a b"','""']);members.append((n,key,n+1,s));n+=1;parts.append(key+':'+t);raw.append(key+ws()+':'+ws()+s)
  else:parts.append(t);raw.append(s)
  n+=count
 left,right=('[',']') if k=='array' else ('{','}')
 return left+ws()+(ws()+','+ws()).join(raw)+ws()+right,left+','.join(parts)+right,n,members
compact=[];objects=[]
for i in range(100):
 s,t,n,mem=gen(3,'object' if i%2 else None);s=ws()+s+ws();compact.append(((s,),t+'\n'))
 if t.startswith('{'):
  out=[str(len(mem)),'absent','absent'];
  for ki,k,vi,v in mem:out.extend([str(ki),k,str(vi),v.replace('\r\n','\n').replace('\r','\n')])
  out.extend(['absent','absent']);objects.append(((s,),'\n'.join(out)+'\n'))
 else:objects.append(((s,),'not-object\n'))
# Exact lexemes, trailing junk, escape and number errors; raw surrogate policy unchanged.
for s in ['',' ','[1,]','{"x":}','[01]','[1e+]','"\\q"','true false','[','{"x":1,}','"unterminated','nullx','["\t"]']:
 compact.append(((s,),'absent\n'));objects.append(((s,),'malformed\n'))
compact += [((' '*65532+'null',),'null\n'),((' '*65533+'null',),'absent\n'),(('"'+'a'*65534+'"',),'"'+'a'*65534+'"\n'),(('"'+'a'*65535+'"',),'absent\n')]
# Python's datetime supplies independent civil/epoch arithmetic.
UTC=dt.timezone.utc; epoch0=dt.datetime(1970,1,1,tzinfo=UTC)
def stamp(x):return x.isoformat(timespec='seconds').replace('+00:00','Z')
def timestamp(x):return int((x.astimezone(UTC)-epoch0).total_seconds())
times=[]
for i in range(120):
 y=rng.choice([1,4,100,400,1600,1900,1969,1970,2000,2024,2100,9999,rng.randint(1,9999)]); m=rng.randint(1,12); d=rng.randint(1,28); off=rng.randint(-1439,1439); dest=rng.randint(-1439,1439)
 x=dt.datetime(y,m,d,rng.randrange(24),rng.randrange(60),rng.randrange(60),tzinfo=dt.timezone(dt.timedelta(minutes=off)))
 try:e=timestamp(x)
 except OverflowError:continue
 try:formatted=stamp(x.astimezone(dt.timezone(dt.timedelta(minutes=dest))))
 except OverflowError:formatted='absent'
 times.append(((stamp(x),str(dest)),f'{e}\n{formatted}\n'))
for s in ['0000-01-01T00:00:00Z','1900-02-29T00:00:00Z','2100-02-29T00:00:00Z','2024-04-31T00:00:00Z','2024-00-01T00:00:00Z','2024-13-01T00:00:00Z','2024-01-00T00:00:00Z','2024-01-01T24:00:00Z','2024-01-01T00:60:00Z','2024-01-01T00:00:60Z','2024-01-01T00:00:00-00:00','2024-01-01T00:00:00+24:00','2024-01-01T00:00:00+03:60','2024-01-01t00:00:00z','2024-01-01 00:00:00Z','2024-01-01T00:00:00.1Z','2024-01-01T00:00:00','0001-01-01T00:00:00+00:01','9999-12-31T23:59:59-00:01','2024-01-01T00:00:00Zx','202a-01-01T00:00:00Z','２０２４-01-01T00:00:00Z']:
 times.append(((s,'0'),'absent\n'))
times.extend([(('1970-01-01T00:00:00+00:00','0'),'0\n1970-01-01T00:00:00Z\n'),(('1970-01-01T00:00:00Z','1440'),'0\nabsent\n'),(('1970-01-01T00:00:00Z','-9223372036854775808'),'0\nabsent\n'),(('0001-01-01T00:00:00Z','-1'),'-62135596800\nabsent\n'),(('9999-12-31T23:59:59Z','1'),'253402300799\nabsent\n')])
for f,cases in [('compact',compact),('object',objects),('time',times)]:
 if len(sys.argv)>3 and f!=sys.argv[3]:continue
 c=O/(f+'.c');ordinary=O/(f+'-ordinary.c');
 if len(sys.argv)<=5:
  require(run(C,'emit','--ownership-required',R/'tests/r43_quickwins'/f'{f}.idiom',c));require(run(C,'emit',R/'tests/r43_quickwins'/f'{f}.idiom',ordinary));assert c.read_bytes()==ordinary.read_bytes(),f
 for cc,opts in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  if len(sys.argv)>4 and cc!=sys.argv[4]:continue
  exe=O/(f+'-'+cc)
  if len(sys.argv)<=5:require(run(cc,'-std=c99','-pedantic-errors','-pthread',*opts,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
  for i,(args,want) in enumerate(cases):
   p=run(exe,*args);ok=(p.returncode,p.stdout,p.stderr)==(0,want,'');rows.append(dict(feature=f,backend=cc,case=i,passed=ok))
   if not ok:print('FAIL',f,cc,i,repr(args)[:300],repr(want)[:300],repr(p.stdout)[:300],p.stderr[:500],flush=True)
  print(f,cc,sum(x['passed'] for x in rows if x['feature']==f and x['backend']==cc),'/',len(cases),flush=True)
(O/'summary.json').write_text(json.dumps({'rows':rows,'passed':sum(x['passed'] for x in rows),'total':len(rows)},indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
