#!/usr/bin/env python3
import datetime as dt,re,random,subprocess,sys,json,os
from pathlib import Path
D=Path(sys.argv[1]);rng=random.Random(46002);base=dt.date(1970,1,1);rows=[]
for mode,pattern in [('ordinal',r'([0-9]{4})-([0-9]{3})'),('week',r'([0-9]{4})-W([0-9]{2})-([1-7])')]:
 for i in range(100):
  v=dt.date.fromordinal(rng.randrange(1,dt.date.max.toordinal()+1));y,w,d=v.isocalendar();s=f'{v.year:04d}-{v.timetuple().tm_yday:03d}' if mode=='ordinal' else f'{y:04d}-W{w:02d}-{d}'
  pos=rng.randrange(len(s));op=rng.randrange(3);ch=rng.choice('0123456789-Wx +\t')
  s=s[:pos]+(ch if op in (0,1) else '')+s[pos+(0 if op==1 else 1):]
  want='absent\n';m=re.fullmatch(pattern,s)
  if m:
   try:
    nums=list(map(int,m.groups()))
    if mode=='ordinal':
     v=dt.date(nums[0],1,1)+dt.timedelta(days=nums[1]-1)
     if v.year!=nums[0]:raise ValueError('ordinal')
    else:v=dt.date.fromisocalendar(*nums)
    want=f'{(v-base).days*86400}\n'
   except (ValueError,OverflowError):pass
  for cc in ('gcc','clang'):
   p=subprocess.run([str(D/cc),mode,s],capture_output=True,text=True,timeout=5,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));rows.append({'mode':mode,'input':s,'backend':cc,'passed':(p.returncode,p.stdout,p.stderr)==(0,want,'')})
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};Path(sys.argv[2]).write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
