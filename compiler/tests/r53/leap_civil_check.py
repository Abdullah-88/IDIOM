#!/usr/bin/env python3
"""Independent civil conversion of synthetic UNIX-leap timestamps."""
import datetime as dt,json,os,struct,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*a):return subprocess.run(list(map(str,a)),env=E,capture_output=True,timeout=120)
def check(n,p,w=None):
 ok=p.returncode==0 and not p.stderr and (w is None or p.stdout==w);row=dict(case=n,passed=ok,rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:200],stderr=p.stderr.decode(errors='replace')[:500]);rows.append(row);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(row,flush=True);assert ok,row
def ep(y,m,d=1):return int(dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp())
def civil(y,m,d,h=0,mi=0,s=0):return ('\n'.join(map(str,[y,m,d,h,mi,s]))+'\n').encode()
def ordinary(t):
 d=dt.datetime.fromtimestamp(t,dt.timezone.utc);return civil(d.year,d.month,d.day,d.hour,d.minute,d.second)
def block(ver,w,leaps):return b'TZif'+ver+b'\0'*15+struct.pack('>6I',0,0,len(leaps),0,1,4)+struct.pack('>iBB',0,0,0)+b'UTC\0'+b''.join(struct.pack('>ii' if w==4 else '>qi',t,c) for t,c in leaps)
def file(ver,ls):return block(ver,4,ls) if ver==b'\0' else block(ver,4,[])+block(ver,8,ls)+b'\nUTC0\n'
cases=[]
def add(n,data,t,w):p=O/(n+'.tzif');p.write_bytes(data);cases.append((n,p,t,w))
a,b,c=ep(1972,7),ep(1973,1),ep(1974,1);end=ep(2025,1);trunc=ep(2017,1)+26
for ver in (b'\0',b'2',b'3',b'4'):
 n=ver.hex();ls=[(a,1),(b+1,2),(c+1,1)];data=file(ver,ls)
 for label,t,w in [('pre',a-1,civil(1972,6,30,23,59,59)),('positive',a,civil(1972,6,30,23,59,60)),('post',a+1,civil(1972,7,1)),('second-pre',b,civil(1972,12,31,23,59,59)),('second-positive',b+1,civil(1972,12,31,23,59,60)),('second-post',b+2,civil(1973,1,1)),('negative-pre',c,civil(1973,12,31,23,59,58)),('negative',c+1,civil(1974,1,1)),('negative-post',c+2,civil(1974,1,1,0,0,1))]:add(n+'-'+label,data,t,w)
 add(n+'-negative-first',file(ver,[(a-1,-1)]),a-1,civil(1972,7,1))
 add(n+'-empty',file(ver,[]),-1,ordinary(-1))
for label,t,w in [('pre',end-1,ordinary(end-3)),('exact',end,b'absent\n'),('after',end+1,b'absent\n')]:add('expiry-'+label,file(b'4',[(a,1),(b+1,2),(end,2)]),t,w)
for label,t,w in [('pre',trunc-1,b'absent\n'),('first-unknown',trunc,b'absent\n'),('next',trunc+1,civil(2017,1,1))]:add('truncated-'+label,file(b'4',[(trunc,27)]),t,w)
for label,t,w in [('minimum',-62135596800,civil(1,1,1)),('maximum',253402300799,civil(9999,12,31,23,59,59)),('below',-62135596801,b'absent\n'),('above',253402300800,b'absent\n'),('i64min',-2**63,b'absent\n'),('i64max',2**63-1,b'absent\n')]:add(label,file(b'4',[]),t,w)
add('bad-month',file(b'4',[(a+10,1)]),a,b'absent\n');add('bad-footer',file(b'4',[(a,1)])[:-1],a,b'absent\n');add('oversize',b'\0'*65537,0,b'absent\n');cases.append(('missing',O/'missing',0,b'absent\n'))
# Deliberately malformed selected data sections with otherwise valid leap records.
def custom(times,indices,types,names,leaps,std=b'',ut=b''):
 return b'TZif\0'+b'\0'*15+struct.pack('>6I',len(ut),len(std),len(leaps),len(times),len(types),len(names))+b''.join(struct.pack('>i',x) for x in times)+bytes(indices)+b''.join(struct.pack('>iBB',*x) for x in types)+names+b''.join(struct.pack('>ii',*x) for x in leaps)+std+ut
for n,times,indices,types,names,std,ut in [('bad-index',[1],[1],[(0,0,0)],b'UTC\0',b'',b''),('bad-transition-order',[2,1],[0,0],[(0,0,0)],b'UTC\0',b'',b''),('bad-dst',[],[],[(0,2,0)],b'UTC\0',b'',b''),('bad-name',[],[],[(0,0,4)],b'UTC\0',b'',b''),('unterminated-name',[],[],[(0,0,0)],b'UTCX',b'',b''),('bad-std',[],[],[(0,0,0)],b'UTC\0',b'\x02',b''),('ut-without-std',[],[],[(0,0,0)],b'UTC\0',b'\0',b'\x01'),('bad-offset',[],[],[(93600,0,0)],b'UTC\0',b'',b'')]:add(n,custom(times,indices,types,names,[(a,1)],std,ut),a,b'absent\n')
add('valid-flags',custom([1],[0],[(0,0,0)],b'UTC\0',[(a,1)],b'\x01',b'\x01'),a,civil(1972,6,30,23,59,60))
src=Path(__file__).with_name('leap_civil.idiom');out=O/'civil.c';check('mandatory emit',run(C,'emit','--ownership-required',src,out));other=O/'ordinary.c';check('ordinary emit',run(C,'emit',src,other));assert out.read_bytes()==other.read_bytes()
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;check(cc+' build',run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',out,'-o',exe))
 for name,p,t,w in cases:check(cc+' '+name,run(exe,p,t),w)
