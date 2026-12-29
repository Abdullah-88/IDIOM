#!/usr/bin/env python3
"""Independent TZif leap-table fixtures; UNIX-leap time, not POSIX time."""
import datetime as dt,json,os,struct,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180)
def ck(name,p,w=None):
 ok=p.returncode==0 and not p.stderr and (w is None or p.stdout==w);rows.append(dict(case=name,passed=ok,rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:100],stderr=p.stderr.decode(errors='replace')[:1000]));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,ok,flush=True);assert ok,rows[-1]
def block(ver,width,leaps):
 return b'TZif'+ver+b'\0'*15+struct.pack('>6I',0,0,len(leaps),0,1,4)+struct.pack('>iBB',0,0,0)+b'UTC\0'+b''.join(struct.pack('>ii' if width==4 else '>qi',t,c) for t,c in leaps)
def file(ver,leaps):return block(ver,4,leaps) if ver==b'\0' else block(ver,4,[])+block(ver,8,leaps)+b'\nUTC0\n'
def epoch(y,m):return int(dt.datetime(y,m,1,tzinfo=dt.timezone.utc).timestamp())
t1=epoch(1972,7);t2=epoch(1973,1)+1;t3=epoch(1974,1)+1;expiry=epoch(2025,1);trunc=epoch(2017,1)+26
cases=[]
def add(n,b,t,w):p=O/(n+'.tzif');p.write_bytes(b);cases.append((n,p,t,str(w)+'\n'))
for ver in (b'\0',b'2',b'3',b'4'):
 n=ver.hex();ls=[(t1,1),(t2,2),(t3,1)]
 for label,t,w in [('before',t1-1,0),('first',t1,1),('before-second',t2-1,1),('second',t2,2),('negative',t3,1),('after',expiry,1)]:add(n+'-'+label,file(ver,ls),t,w)
 add(n+'-empty',file(ver,[]),0,0)
 add(n+'-negative-first',file(ver,[(t1-1,-1)]),t1,-1)
for label,t,w in [('before',expiry-1,2),('exact',expiry,'absent'),('after',expiry+1,'absent')]:add('expiry-'+label,file(b'4',[(t1,1),(t2,2),(expiry,2)]),t,w)
for label,t,w in [('before',trunc-1,'absent'),('at',trunc,27),('after',trunc+1,27)]:add('truncated-'+label,file(b'4',[(trunc,27)]),t,w)
for n,ver,ls in [('repeat-v3',b'3',[(t1,1),(expiry,1)]),('repeat-mid',b'4',[(t1,1),(t2,1),(expiry,2)]),('bad-jump',b'4',[(t1,1),(t2,3)]),('bad-order',b'4',[(t1,1),(t1,2)]),('bad-month',b'4',[(t1+10,1)]),('negative-time',b'4',[(-1,1)]),('truncated-v3',b'3',[(trunc,27)]),('huge-time',b'4',[(2**63-1,1)])]:add(n,file(ver,ls),expiry,'absent')
add('malformed-footer',file(b'4',[(t1,1)])[:-1],t1,'absent');add('oversize',b'\0'*65537,0,'absent');add('short',b'TZif',0,'absent');add('truncated-body',file(b'\0',[(t1,1)])[:-1],t1,'absent');cases.append(('missing',O/'missing',0,'absent\n'))
real=Path('/usr/share/zoneinfo/right/UTC')
if real.exists():cases.append(('installed-right-UTC',real,1500000000,'27\n'))
src=Path(__file__).with_name('leaps.idiom');c=O/'leaps.c';ck('mandatory emission',run(C,'emit','--ownership-required',src,c));other=O/'ordinary.c';ck('ordinary emission',run(C,'emit',src,other));assert c.read_bytes()==other.read_bytes()
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;ck(cc+' build',run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
 for name,p,t,w in cases:ck(cc+' '+name,run(exe,p,t),w.encode())
