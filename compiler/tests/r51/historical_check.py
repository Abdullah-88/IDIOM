#!/usr/bin/env python3
"""Exact second-level historical offset and conservative selected-block validation."""
import datetime,json,os,struct,subprocess,sys,zoneinfo
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'); rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180)
def ck(n,p,w=None):
 ok=p.returncode==0 and not p.stderr and (w is None or p.stdout==w);rows.append(dict(case=n,passed=ok,rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:100],stderr=p.stderr.decode(errors='replace')[:1000]));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,ok,flush=True);assert ok,rows[-1]
def block(ver,width,times,indices,offsets,names=b'LMT\0',dst=0):
 return b'TZif'+ver+b'\0'*15+struct.pack('>6I',0,0,0,len(times),len(offsets),len(names))+b''.join(struct.pack('>i' if width==4 else '>q',t) for t in times)+bytes(indices)+b''.join(struct.pack('>iBB',off,dst,0) for off in offsets)+names
def v1(t,ix,o,**kw):return block(b'\0',4,t,ix,o,**kw)
def v2(t,ix,o,ver=b'2',tail=b'\n\n',**kw):return block(ver,4,[],[],[0])+block(ver,8,t,ix,o,**kw)+tail
cases={}
def add(n,b,w):p=O/(n+'.tzif');p.write_bytes(b);cases[n]=(p,str(w)+'\n')
for name,offset in [('west',-2670),('east',19845),('zero',0),('low',-89999),('high',93599)]:
 add('v1-'+name,v1([-100,100],[0,0],[offset]),offset);add('v2-'+name,v2([-100,100],[0,0],[offset]),offset)
add('v1-fixed',v1([],[],[19845]),19845)
add('v2-fixed',v2([],[],[0],tail=b'\nUTC0\n'),0)
add('v3-change',v2([-100,0,100],[0,1,0],[-2670,19845],ver=b'3'),19845)
add('v4-change',v2([-100,0,100],[0,1,0],[-2670,19845],ver=b'4'),19845)
for n,b in {'prehistory':v1([1,100],[0,0],[1]),'posttable':v2([-100,-1],[0,0],[1]),'bad-order':v2([-100,-100,100],[0,0,0],[1]),'bad-index':v1([-100,100],[0,1],[1]),'bad-offset':v1([-100,100],[0,0],[93600]),'bad-name':v1([-100,100],[0,0],[1],names=b'X'),'bad-flag':v1([-100,100],[0,0],[1],dst=2),'bad-footer':v2([-100,100],[0,0],[1],tail=b'\nX\nX\n'),'v1-trailing':v1([-100,100],[0,0],[1])+b'X','v2-truncated':v2([-100,100],[0,0],[1])[:-1],'v2-fixed-conflict':v2([],[],[60],tail=b'\nUTC0\n'),'empty':b'','oversize':b'\0'*65537}.items():add(n,b,'absent')
for name in ('Africa/Monrovia','Europe/Amsterdam','Asia/Kolkata','Asia/Baghdad','America/New_York','Etc/UTC'):
 p=Path('/usr/share/zoneinfo')/name
 if not p.exists():continue
 # Only explicit history or fixed UTC, never assert post-table extrapolation.
 if name=='Asia/Baghdad':continue
 if name=='Asia/Kolkata':continue
 z=zoneinfo.ZoneInfo(name);w=int(datetime.datetime.fromtimestamp(0,z).utcoffset().total_seconds());cases[name]=(p,str(w)+'\n')
cases['missing']=(O/'missing','absent\n')
src=Path(__file__).with_name('historical.idiom'); c=O/'historical.c';q=run(C,'emit','--ownership-required',src,c);ck('mandatory emission',q)
ordinary=O/'ordinary.c';ck('ordinary emission',run(C,'emit',src,ordinary));assert c.read_bytes()==ordinary.read_bytes()
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;ck(cc+' build',run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe))
 for n,(p,w) in cases.items():ck(cc+' '+n,run(exe,p),w.encode())
