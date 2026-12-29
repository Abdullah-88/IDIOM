#!/usr/bin/env python3
"""R15 native library qualification; independent Python reference outputs only."""
import argparse, datetime as dt, decimal, json, os, random, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--quick',action='store_true');a=p.parse_args()
R=Path(__file__).resolve().parents[2];F=Path(__file__).resolve().parent;C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_MODULE_DIAGNOSTICS='1',ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rng=random.Random(1515);rows=[]
def run(cmd):
 q=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True,timeout=180);return q.returncode,q.stdout,q.stderr
def record(name,ok,detail=None):
 rows.append({'case':name,'passed':bool(ok),'detail':detail});(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL',detail if not ok else '',flush=True)
def literal(s):return json.dumps(s,ensure_ascii=False)
def jlist(s):return json.dumps(s,separators=(',',':'))
def num(n):return str(n) if n>=0 else 'negative '+str(-n)
def epoch_out(n):
 if not -62135596800<=n<=253402300799:return 'absent\n'
 d=dt.datetime(1970,1,1)+dt.timedelta(seconds=n)
 return '\n'.join(map(str,[d.year,d.month,d.day,d.hour,d.minute,d.second,n]))+'\n'
def number_out(token):
 try:
  # json grammar first, Decimal for exact arithmetic (not binary floating point).
  v=json.loads(token,parse_int=decimal.Decimal,parse_float=decimal.Decimal)
  if not isinstance(v,decimal.Decimal) or not v.is_finite() or v!=v.to_integral_value() or not -(2**63)<=v<=2**63-1:return 'absent\n'
  return str(int(v))+'\n'
 except (ValueError,decimal.DecimalException,OverflowError):return 'absent\n'
fixed_numbers=['1.0','1200e-2','0.00001e5','-9223372036854775808.000','92233720368547758070e-1','9223372036854775808.0','1.1','0e999999999999999999999999999999999999','1e999999999999999999999999999999999999','1e-999999999999999999999999999999999999','01','1e','1e+2']
number_expected='1\n12\n1\n-9223372036854775808\n9223372036854775807\nabsent\nabsent\n0\nabsent\nabsent\nabsent\nabsent\n100\n[0,128512]\n'
calendar_expected=''.join(epoch_out(n) for n in [0,-1,-62135596800,253402300799,-62135596801,253402300800,951782400,-2203891200])+'invalid\n'*12
json_expected='[97,98,99]\n[0,127,128,2047,2048,65535,65536,1114111]\nabsent\nabsent\nabsent\n[10,9,8,12,13,47,92,34]\n[233,20013,128512]\n[]\nabsent\nabsent\n'+r'"\u0000\u0022\u005c\u00e9\uffff\ud800\udc00\udbff\udfff"'+'\n""\nabsent\nabsent\nabsent\n'
fixtures={n:[(F/(n+'.idiom')).read_text(),expected,0] for n,expected in [('json',json_expected),('calendar',calendar_expected),('tree',number_expected),('query','1\n3\n5\nabsent\nabsent\nabsent\nabsent\n')]}
# Dates near century boundaries plus uniform epochs across the complete domain.
for n in [rng.randrange(-62135596800,253402300800) for _ in range(80)]:
 f=fixtures['calendar'];f[0]+=f'        perform printEpoch taking {num(n)}\n';f[1]+=epoch_out(n);f[2]+=1
# Unicode scalar sequences in both raw and escaped JSON representations.
for _ in range(30):
 vals=[rng.choice([rng.randrange(0,128),rng.randrange(128,0xd800),rng.randrange(0xe000,0x110000)]) for _ in range(rng.randrange(1,9))];s=''.join(map(chr,vals))
 for ascii_only in [True,False]:
  token=json.dumps(s,ensure_ascii=ascii_only);f=fixtures['json'];f[0]+=f'        perform printDecoded taking {literal(token)}\n';f[1]+=jlist(vals)+'\n';f[2]+=1
for _ in range(80):
 n=rng.randrange(-10**21,10**21);scale=rng.randrange(0,10);exp=rng.randrange(-12,13);digits=str(abs(n)).zfill(scale+1);token=('-' if n<0 else '')+(digits[:-scale]+'.'+digits[-scale:] if scale else digits)+'e'+str(exp)
 f=fixtures['tree'];f[0]+=f'        perform printNumber taking {literal(token)}\n';f[1]+=number_out(token);f[2]+=1
for name,(src,expected,count) in fixtures.items():
 s=O/(name+'.idiom');s.write_text(src);(O/(name+'.expected')).write_text(expected);c=O/(name+'.c');q=run([C,'emit',s,c]);record(name+'-emit',q[0]==0,q if q[0] else {'differential_cases':count});
 if q[0]:continue
 strict=O/(name+'-strict.c');q=run([C,'emit','--ownership-required',s,strict]);record(name+'-strict-parity',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 forced=O/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 lanes=[('gcc','gcc',['-O2'],c),('clang','clang',['-O2'],c),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],c),('forced','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],forced)]
 if a.quick:lanes=lanes[:1]
 for lane,cc,flags,source in lanes:
  b=O/(name+'-'+lane);q=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime',*flags,source,'-o',b]);record(name+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run([b]);(O/(name+'-'+lane+'.stdout')).write_text(q[1]);(O/(name+'-'+lane+'.stderr')).write_text(q[2]);record(name+'-'+lane+'-run',q==(0,expected,''),{'exit':q[0],'stderr':q[2],'lines':len(q[1].splitlines()),'equal':q[1]==expected})
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
