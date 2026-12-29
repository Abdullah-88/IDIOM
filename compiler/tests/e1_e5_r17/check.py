#!/usr/bin/env python3
"""R17 native conformance. Host Python is only fixture/oracle infrastructure."""
import argparse, datetime, json, os, random, re, struct, subprocess, zoneinfo
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--quick',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);F=Path(__file__).resolve().parent;R=F.parents[1];rows=[]
env=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=180);return q.returncode,q.stdout,q.stderr
def ck(n,b,detail=None):
 rows.append(dict(case=n,passed=bool(b),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if b else 'FAIL',detail if not b else '',flush=True)
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime']
pat=(F/'pattern.idiom').read_text();quote=(F/'quoted.idiom').read_text();tz=(F/'tzif.idiom').read_text();pos={'pattern':(pat,'hello\n42\ntrue\nmissing\n'),'quoted':(quote,'19:17:65\n{2}\nbrace } and { inside:BC:6\n--not a comment:A\n')}
# Escapes in inner string source are escaped again for the outer template.
inner=['"quote: \\" and slash: \\\\"','"line\\nnext"','"\\u{1f600}"']
extra='module Escapes contains\n    routine main of type action implements\n'+''.join('        show interpolate '+json.dumps('{'+s+'}')+'\n' for s in inner)
pos['quote-escapes']=(extra,'quote: " and slash: \\\nline\nnext\n😀\n')
# Reuse actual binary TZif data from system fixtures with independent zoneinfo oracle.
# Avoid C99 >4095-character literals by chunking each hex string.
rng=random.Random(1717);queries=[1710053999,1710054000,1730613599,1730613600]+[rng.randrange(1704067200,1735689600) for _ in range(16)]
start=tz.index('        create mutable hexBuffer');end=tz.index('        create hexText',start);base=tz[:start];tail=tz[end:];tail=tail[:tail.index('                perform printOffset')]+''.join(f'                perform printOffset taking win and {x}\n' for x in queries)+'                perform printOffset taking win and 1735689600\n            when absent of TzifWindow then\n                show "load failed"\n'
def zone_source(data):
 hx=data.hex();return base+'        create mutable hexBuffer of type text buffer set to empty text buffer\n'+''.join(f'        append text "{hx[i:i+2048]}" into hexBuffer\n' for i in range(0,len(hx),2048))+tail
for name in ['America/New_York','Europe/Berlin','Australia/Sydney','Pacific/Auckland']:
 data=(Path('/usr/share/zoneinfo')/name).read_bytes();z=zoneinfo.ZoneInfo(name);want=''.join(str(int(datetime.datetime.fromtimestamp(x,z).utcoffset().total_seconds())//60)+'\n' for x in queries)+'absent\n';pos['tz-'+name.replace('/','-')]=(zone_source(data),want)
# Fixed tails can extend the finite window only when they match the table.
lo,hi=2524608000,2556144000
for name in ['Etc/UTC','Etc/GMT-3','Asia/Kolkata','Asia/Baghdad','America/New_York']:
 data=(Path('/usr/share/zoneinfo')/name).read_bytes();z=zoneinfo.ZoneInfo(name)
 src=zone_source(data).replace('1704067200 and 1735689600',f'{lo} and {hi}')
 begin=src.index('                perform printOffset');end=src.index('            when absent of TzifWindow',begin)
 xs=[lo,lo+86400,hi-86400,hi-1,hi];src=src[:begin]+''.join(f'                perform printOffset taking win and {x}\n' for x in xs)+src[end:]
 expected='load failed\n' if name=='America/New_York' else ''.join(str(int(datetime.datetime.fromtimestamp(x,z).utcoffset().total_seconds())//60)+'\n' for x in xs[:-1])+'absent\n'
 pos['fixed-'+name.replace('/','-')]=(src,expected)
pos['tz-local']=((F/'tzif_local.idiom').read_text(),'-300\n-240\n-240\n-300\nabsent\ngap\n1730611800\n1730615400\ninvalid\n3\n0\n-240\nabsent\n')
# Malformed source data must yield absent (never an index trap).
data=(Path('/usr/share/zoneinfo')/'America/New_York').read_bytes(); counts=struct.unpack('>6I',data[20:44]);ut,st,leap,times,types,chars=counts;second=44+times*5+types*6+chars+leap*8+st+ut;times2=struct.unpack('>I',data[second+32:second+36])[0];badidx=second+44+times2*8
for n,blob in {'badmagic':b'X'+data[1:],'truncated':data[:second+45],'badtype':data[:badidx]+b'\xff'+data[badidx+1:],'badcount':data[:second+32]+b'\xff\xff\xff\xff'+data[second+36:],'badfooter':data[:-1]+b'X'}.items():pos['tz-'+n]=(zone_source(blob),'load failed\n')
for n,(src,want) in pos.items():
 s=O/(n+'.idiom');s.write_text(src);c=O/(n+'.c');q=run(C,'emit',s,c);ck(n+'-emit',q[0]==0,q)
 if q[0]:continue
 strict=O/(n+'-strict.c');q=run(C,'emit','--ownership-required',s,strict);ck(n+'-strict',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 lanes=[('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])];lanes=lanes[:1] if a.quick else lanes
 for lane,cc,opts in lanes:
  b=O/(n+'-'+lane);q=run(cc,*flags,*opts,c,'-o',b);ck(n+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run(b);ck(n+'-'+lane+'-run',q==(0,want,''),{'observed':q,'expected':want})
# Invalid patterns must fail closed and preserve existing output.
needle='child as (labelText as label of type string and amount as number of type integer) and flag as enabled of type boolean'
neg={n:pat.replace(needle,x,1) for n,x in {'missing-field':'child as (missingField as label of type string and amount as number of type integer) and flag as enabled of type boolean','wrong-type':needle.replace('label of type string','label of type integer'),'duplicate-field':needle.replace('amount as number','labelText as number'),'duplicate-binder':needle.replace('enabled of type boolean','number of type boolean'),'non-record':needle.replace('flag as enabled of type boolean','flag as (amount as enabled of type boolean)'),'empty':'','missing-annotation':needle.replace(' of type string',''),'trailing-and':needle+' and','private-field':needle.replace('labelText as label','e2internal_tag as label')}.items()}
neg['nullary-payload']=pat.replace('when Missing from Packet then','when Missing from Packet as (flag as enabled of type boolean) then',1)
neg['arm-escape']=pat+'        show label\n';neg['nonexhaustive']=pat.replace('            when Missing from Packet then\n                show "missing"\n','',1)
# Refutable child patterns and arbitrary calls remain deliberately unsupported.
neg['nested-variant']=pat.replace(needle,'child as (choice Wrapped from Packet as value)')
for n,src in neg.items():
 s=O/(n+'.idiom');s.write_text(src)
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,s,c);ck(n+'-'+mode,q[0]==2 and c.read_text()=='KEEP\n',q)
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
