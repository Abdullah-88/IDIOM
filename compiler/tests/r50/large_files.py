#!/usr/bin/env python3
"""Independent complete-read and TZif boundary oracle; no host parser in applications."""
import datetime,json,os,resource,struct,subprocess,sys,zoneinfo
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'); rows=[]
def run(*args,limit=False):
 def restrict():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
 return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180,preexec_fn=restrict if limit else None)
def check(name,ok,p=None):
 rows.append(dict(case=name,passed=bool(ok),rc=p.returncode if p else None,stderr=p.stderr.decode(errors='replace')[:2000] if p else None));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n'); print(name,bool(ok),flush=True)
def emit(name,src):
 c=O/(name+'.c');p=run(C,'emit','--ownership-required',src,c);check(name+' strict emission',p.returncode==0,p);assert p.returncode==0,p.stderr
 q=O/(name+'-ordinary.c');p=run(C,'emit',src,q);check(name+' ordinary parity',p.returncode==0 and q.read_bytes()==c.read_bytes(),p);return c
read=emit('read',Path(__file__).with_name('complete_read.idiom')); tzif=emit('tzif',Path(__file__).with_name('tzif_once.idiom'))
def fixed_zone(size):
 # A standards-shaped fixed UTC v2 file: two headers, two ttinfo rows,
 # two abbreviation tables, and a POSIX tail. Arbitrary unused abbreviation
 # bytes are NUL, so the referenced UTC string remains valid.
 assert size>=114 and size%2==0
 n=(size-106)//2; names=b'UTC\0'+b'\0'*(n-4)
 h=b'TZif2'+bytes(15)+struct.pack('>6I',0,0,0,0,1,n)
 block=h+struct.pack('>iBB',0,0,0)+names
 data=block*2+b'\nUTC0\n';assert len(data)==size;return data
readcases=[]
for size in (0,1,4096,4097,32768,65535,65536,65537):
 p=O/f'raw-{size}';p.write_bytes(bytes([i%251 for i in range(size)]));readcases.append((p,65536,str(size) if size<=65536 else 'absent'))
for size,cap in ((0,0),(1,0),(1,1),(4096,4095),(4097,4097),(0,-1),(0,65537)):
 readcases.append((O/f'raw-{size}',cap,str(size) if 0<=cap<=65536 and size<=cap else 'absent'))
readcases += [(O/'missing',65536,'absent'),(O,65536,'absent')]
tzcases=[]
for size in (4096,4098,8192,32768,65534,65536,65538):
 p=O/f'fixed-{size}.tzif';data=fixed_zone(size);p.write_bytes(data)
 with p.open('rb') as f:z=zoneinfo.ZoneInfo.from_file(f)
 want=''.join(str(int(datetime.datetime.fromtimestamp(t,z).utcoffset().total_seconds())//60)+'\n' for t in (1710053999,1730613600)) if size<=65536 else 'absent\n'
 tzcases.append((p,want))
for name in ('America/New_York','Europe/Berlin','Australia/Sydney','Asia/Baghdad','Asia/Kolkata','Pacific/Auckland','Etc/UTC'):
 p=Path('/usr/share/zoneinfo')/name;z=zoneinfo.ZoneInfo(name);want=''.join(str(int(datetime.datetime.fromtimestamp(t,z).utcoffset().total_seconds())//60)+'\n' for t in (1710053999,1730613600));tzcases.append((p,want))
for name,data in [('empty',b''),('bad',b'X'+fixed_zone(8192)[1:]),('trunc',fixed_zone(8192)[:-1])]:
 p=O/(name+'.tzif');p.write_bytes(data);tzcases.append((p,'absent\n'))
tzcases += [(O/'missing','absent\n'),(O,'absent\n')]
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 for name,c,cases in [('read',read,readcases),('tzif',tzif,tzcases)]:
  exe=O/(name+'-'+cc);p=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);check(name+' '+cc+' build',p.returncode==0,p);assert p.returncode==0,p.stderr
  for case in cases:
   args=[case[0],case[1]] if name=='read' else [case[0]];want=case[-1]+('\n' if name=='read' else '');
   if name=='read' and case[-1]!='absent':want+=str(sum(case[0].read_bytes()))+'\n'
   p=run(exe,*args,limit=True);check(name+' '+cc+' '+str(args),p.returncode==0 and p.stdout==want.encode() and not p.stderr,p)
assert all(r['passed'] for r in rows),rows
