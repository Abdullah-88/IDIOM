#!/usr/bin/env python3
"""Native R16 library and compiler verification. No Python implementation used by applications."""
import argparse,datetime as dt,decimal,json,os,random,re,subprocess,shutil,zoneinfo
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--libraries-only',action='store_true');p.add_argument('--quick',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];F=Path(__file__).resolve().parent
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_MODULE_DIAGNOSTICS='1',ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(cmd):
 q=subprocess.run(list(map(str,cmd)),env=E,capture_output=True,text=True,timeout=180);return q.returncode,q.stdout,q.stderr
def check(name,ok,detail=None):
 rows.append(dict(case=name,passed=bool(ok),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL',detail if not ok else '',flush=True)
def number(token):
 m=re.fullmatch(r'(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?(?:[eE]([+-]?)([0-9]+))?',token)
 if not m:return 'absent\nabsent\n'
 sign,whole,frac,es,ed=m.groups();frac=frac or '';ed=(ed or '0').lstrip('0') or '0';digits=(whole+frac).lstrip('0') or '0';en=es=='-' and ed!='0';out='\n'.join([str(bool(sign)).lower(),digits,str(len(frac)),str(en).lower(),ed])+'\n'
 if digits=='0':return out+'0\n'
 # Python Decimal handles the small exponents used in differential samples.
 if len(ed)>5:return out+'absent\n'
 v=decimal.Decimal(token)
 if v!=v.to_integral_value() or v.adjusted()>=65536:return out+'absent\n'
 return out+str(int(v))+'\n'
def literal(s):return json.dumps(s,ensure_ascii=False)
def num(x):return str(x) if x>=0 else 'negative '+str(-x)
def shifted(epoch,mins):
 if not -62135596800<=epoch<=253402300799 or not -1439<=mins<=1439 or not -62135596800<=epoch+mins*60<=253402300799:return 'absent\n'
 d=dt.datetime(1970,1,1)+dt.timedelta(seconds=epoch+mins*60);return '\n'.join(map(str,[d.year,d.month,d.day,d.hour,d.minute,d.second,epoch]))+'\n'
rng=random.Random(1616)
base_numbers=['-0.000e-000','-0.001200e+0003','123456789012345678901234567890.00e2','1e9999999999999999999999999999999999999999','1e-9999999999999999999999999999999999999999','01','1e','1.5']
source=(F/'decimal.idiom').read_text();expected=''.join(number(t) for t in base_numbers)
for _ in range(80):
 n=rng.randrange(-10**70,10**70);scale=rng.randrange(0,20);exp=rng.randrange(-25,35);d=str(abs(n)).zfill(scale+1);t=('-' if n<0 else '')+(d[:-scale]+'.'+d[-scale:] if scale else d)+'e'+str(exp);source+=f'        perform checkNumber taking {literal(t)}\n';expected+=number(t)
fixtures={'decimal':(source,expected)}
source=(F/'offset.idiom').read_text();expected='0\n345\n-210\n1439\nabsent\nabsent\nabsent\nabsent\n'+''.join(shifted(e,m) for e,m in [(0,345),(0,-210),(-62135596800,-1),(253402300799,1),(0,1440)])
for _ in range(80):
 e=rng.randrange(-62135596800,253402300800);m=rng.randrange(-1439,1440);source+=f'        perform roundtrip taking {num(e)} and {num(m)}\n';expected+=shifted(e,m)
fixtures['offset']=(source,expected)
zone=zoneinfo.ZoneInfo('America/New_York')
def zone_output(e):
 d=dt.datetime.fromtimestamp(e,zone);return '\n'.join(map(str,[d.year,d.month,d.day,d.hour,d.minute,d.second,int(d.utcoffset().total_seconds())//60]))+'\n'
def local_output(m,d,h,n):
 try:local=dt.datetime(2024,m,d,h,n)
 except ValueError:return 'invalid\n'
 candidates=set()
 for fold in (0,1):
  e=int(local.replace(tzinfo=zone,fold=fold).timestamp())
  if dt.datetime.fromtimestamp(e,zone).replace(tzinfo=None)==local:candidates.add(e)
 if not candidates:return 'gap\n'
 return ('unique' if len(candidates)==1 else 'ambiguous')+'\n'+''.join(str(e)+'\n' for e in sorted(candidates))
source=(F/'timezones.idiom').read_text();expected=''.join(zone_output(e) for e in [1710053999,1710054000,1730613599,1730613600])+''.join(local_output(*v) for v in [(3,10,1,30),(3,10,2,30),(3,10,3,30),(11,3,1,30),(11,3,2,30),(2,30,0,0)])
for e in [rng.randrange(1704067200,1735689600) for _ in range(40)]:
 source+=f'        perform showLocal taking {e}\n';expected+=zone_output(e)
for m,d,h,n in [(rng.choice([3,11]),rng.choice([3,10]),rng.randrange(0,5),rng.randrange(0,60)) for _ in range(40)]:
 source+=f'        perform resolve taking {m} and {d} and {h} and {n}\n';expected+=local_output(m,d,h,n)
fixtures['timezones']=(source,expected)
if not a.libraries_only:
 shutil.copyfile(F/'modules/SignalTypes.idiom',O/'SignalTypes.idiom')
 fixtures.update(module_variants=((F/'modules/main.idiom').read_text(),'71\nactive\n'),qualified=((F/'qualified.idiom').read_text(),'42\nonline\nstopped\n'),interpolation=((F/'interpolation.idiom').read_text(),'19:17:65\n{2}\nbrace } and { inside:BC:6\n--not a comment:A\n'),token_names=((F/'token_names.idiom').read_text(),'81\n'))
for name,(source,expected) in fixtures.items():
 s=O/(name+'.idiom');s.write_text(source);(O/(name+'.expected')).write_text(expected);c=O/(name+'.c');q=run([C,'emit',s,c]);check(name+'-emit',q[0]==0,q)
 if q[0]:continue
 strict=O/(name+'-strict.c');q=run([C,'emit','--ownership-required',s,strict]);check(name+'-strict-parity',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 forced=O/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 lanes=[('gcc','gcc',['-O2'],c),('clang','clang',['-O2'],c),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],c),('forced','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],forced)]
 if a.quick:lanes=lanes[:1]
 for lane,cc,flags,src in lanes:
  b=O/(name+'-'+lane);q=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime',*flags,src,'-o',b]);check(name+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run([b]);(O/(name+'-'+lane+'.stdout')).write_text(q[1]);(O/(name+'-'+lane+'.stderr')).write_text(q[2]);check(name+'-'+lane+'-run',q==(0,expected,''),{'exit':q[0],'stderr':q[2],'equal':q[1]==expected})
if not a.libraries_only:
 base=(F/'qualified.idiom').read_text();neg={'ambiguous-constructor':base.replace('choice Ready from Traffic taking 42','choice Ready taking 42'),'unknown-family':base.replace('choice Ready from Traffic taking 42','choice Ready from Missing taking 42'),'wrong-family':base.replace('choice Ready from Traffic taking 42','choice Ready from Device taking "wrong"'),'wrong-payload':base.replace('choice Ready from Traffic taking 42','choice Ready from Traffic taking "wrong"'),'ambiguous-pattern':base.replace('when Stop from Traffic then','when Stop then'),'mixed-family':base.replace('when Stop from Traffic then','when Stop from Device then'),'duplicate-pattern':base.replace('when Ready from Traffic as value then\n                        show value','when Stop from Traffic then\n                        show 0'),'duplicate-declaration':base.replace('choice Ready taking integer','choice Stop taking integer')}
 mod=(F/'modules/main.idiom').read_text();neg.update({'module-ambiguous':mod.replace('choice Ready from Traffic from Signals taking 71','choice Ready from Signals taking 71'),'module-unqualified':mod.replace('choice Ready from Traffic from Signals taking 71','choice Ready taking 71'),'module-wrong-family':mod.replace('choice Ready from Traffic from Signals taking 71','choice Ready from Device taking "wrong"'),'module-unknown-family':mod.replace('choice Ready from Traffic from Signals taking 71','choice Ready from Missing taking 71'),'module-wrong-qualifier':mod.replace('choice Ready from Traffic from Signals taking 71','choice Ready from Traffic from Missing taking 71')})
 exprbase='module Reject contains\n    routine main of type action implements\n        create n of type integer set to 4\n'
 for name,expr in {'unknown-index':'{item at index 0 in missing}','wrong-index-type':'{item at index true in n}','move':'{move n}','routine-call':'{unknown taking n}','symbol-outside-math':'{n + 1}','comment-outside':'{n -- comment}','unclosed-inner-string':'{\\"x}','call-in-slice':'{slice of unknown taking n from index mathematical (0) taking 1}'}.items():neg['interp-'+name]=exprbase+'        show interpolate "'+expr+'"\n'
 for name,source in neg.items():
  s=O/(name+'.idiom');s.write_text(source)
  for lane,flags in [('ordinary',[]),('strict',['--ownership-required'])]:
   c=O/(name+'-'+lane+'.c');c.write_text('KEEP\n');q=run([C,'emit',*flags,s,c]);check(name+'-'+lane,q[0]==2 and c.read_text()=='KEEP\n',q)
if not a.libraries_only:
 q=run([C,'typed-interfaces',O/'module_variants.idiom']);ok=False
 if q[0]==0:
  d=json.loads(q[1]);m=next(m for m in d['modules'] if m['module']=='SignalTypes');families={e['name']:{v['name']:v['identity'] for v in e['signature']['variants']} for e in m['exports']};ok=all(families['Traffic'][name]!=families['Device'][name] for name in ['Ready','Stop']);(O/'typed-interfaces.json').write_text(q[1])
 check('module-variant-typed-identities',ok,q if not ok else families)
print(sum(x['passed'] for x in rows),'/',len(rows),flush=True);raise SystemExit(not all(x['passed'] for x in rows))
