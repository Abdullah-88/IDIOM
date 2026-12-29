#!/usr/bin/env python3
"""Run the complete bounded file loader in ordinary and strict modes, not a host parser."""
import datetime,json,os,resource,subprocess,sys,zoneinfo
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args,limit=False):
 def restrict():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
 return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180,preexec_fn=restrict if limit else None)
def ck(name,ok,p=None):
 rows.append({'case':name,'passed':bool(ok),'rc':p.returncode if p else None,'stderr':p.stderr.decode(errors='replace')[:2000] if p else None});(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,bool(ok),flush=True)
src=Path(__file__).with_name('tzif_load.idiom');c=O/'tzif.c';ordinary=O/'ordinary.c';q=run(C,'emit','--ownership-required',src,c);ck('strict native emission',q.returncode==0,q);assert q.returncode==0,q.stderr
q=run(C,'emit',src,ordinary);ck('ordinary C99 equality',q.returncode==0 and ordinary.read_bytes()==c.read_bytes(),q)
fixtures={}
for name in ('America/New_York','Europe/Berlin','Australia/Sydney','Pacific/Auckland','Etc/UTC','Asia/Baghdad','Asia/Kolkata'):
 path=Path('/usr/share/zoneinfo')/name;data=path.read_bytes();assert len(data)<4096,(name,len(data));z=zoneinfo.ZoneInfo(name);want=''.join(str(int(datetime.datetime.fromtimestamp(t,z).utcoffset().total_seconds())//60)+'\n' for t in (1710053999,1730613600));fixtures[name]=(path,want)
data=(Path('/usr/share/zoneinfo')/'America/New_York').read_bytes()
for name,data in {'empty':b'','bad-magic':b'X'+data[1:],'truncated':data[:50],'exact-cap':data+b'\0'*(4096-len(data)),'oversized':data+b'\0'*(4097-len(data))}.items():
 path=O/(name+'.tzif');path.write_bytes(data);fixtures[name]=(path,'absent\n')
fixtures['missing']=(O/'does-not-exist','absent\n');fixtures['directory']=(O,'absent\n')
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;q=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);ck(cc+' build',q.returncode==0,q)
 if q.returncode:continue
 for name,(path,want) in fixtures.items():
  q=run(exe,path,limit=True);ck(cc+' '+name,q.returncode==0 and q.stdout==want.encode() and not q.stderr,q)
assert all(x['passed'] for x in rows),rows
