#!/usr/bin/env python3
"""Verify each emitted multi-owner scope against independent acquisition masks and native CFG."""
import json,os,re,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; exe=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120)
def good(*args):
 z=run(*args);assert z.returncode==0,(args,z.stdout,z.stderr);return z

def source(paths,close=True):
 n=len(paths[0]);s='module Probe contains\n    routine consume of type action taking '+' and '.join(f'f{i} of type FileResource' for i in range(n))+' implements\n'
 for i in range(n):s+=f'        show read resource byte at f{i}\n'
 if close:
  for i in range(n):s+=f'        show read resource close at f{i}\n'
 s+='    routine main of type action implements\n        show "start"\n'
 for k,region in enumerate(paths):
  s+='        attempt\n'
  for i,path in enumerate(region):s+=f'            create owner{k}_{i} of type FileResource set to read resource open at {json.dumps(path)}\n'
  s+='            perform consume taking '+' and '.join(f'owner{k}_{i}' for i in reversed(range(n)))+f'\n        recover taking failure{k} of type FileResourceFailure then\n            show "caught{k}"\n        show "after{k}"\n'
 return s+'        show "done"\n'

def check(name,fn):
 try: extra=fn() or {};rows.append(dict(case=name,passed=True,**extra));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n')

def positive(name,paths,expected,close=True):
 n=len(paths[0]);k=len(paths);p=out/(name+'.idiom');p.write_text(source(paths,close));a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json')
 good(exe,'emit',p,a);good(exe,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes();c=a.read_text();assert c.count('idiom_rabi_enter_planned_files_staged(')==k
 good(exe,'semantic','--resource-cfg-check',p,j);r=json.loads(j.read_text());assert r['post_type_checked'] and r['executable_admission'];q=r['cfg'];assert len(q['parameters'])==n and len(q['callers'])==1 and all(v['verified'] for v in q['parameters']+q['callers']) and len(q['call_phases'])==k
 plans=re.findall(r'idiom_issue_resource_plan\(\(const uint64_t\[\]\)\{([^}]*)\},(\d+)\)',c);assert len(plans)==k
 schedules=re.findall(r'idiom_issue_resource_exit_plan\(\(const unsigned char\[\]\)\{([^}]*)\},\(const int64_t\[\]\)\{([^}]*)\},\(const unsigned char\[\]\)\{([^}]*)\},(\d+)\)',c);assert len(schedules)==k
 bysite={b['exit_edges'][0]['acquisition_site']:b for b in q['callers'][0]['bindings']};assert len(bysite)==k*n;seen=set()
 for plan,sched in zip(plans,schedules):
  sites=[int(v) for v in plan[0].strip(',').split(',')];assert len(sites)==int(plan[1])==n and len(set(sites))==n and not seen.intersection(sites);seen.update(sites)
  masks,origins,modes=([int(v) for v in g.strip(',').split(',')] for g in sched[:3]);assert int(sched[3])==n+3 and len(masks)==n*(n+3)
  expected_masks=[[1]*(n-i)+[2]*i for i in range(n)]+[[2]*n,[4]*n,[4]*n]
  assert [masks[i*n:(i+1)*n] for i in range(n+3)]==expected_masks
  for i,(origin,mode) in enumerate(zip(origins,modes)):
   for col,site in enumerate(sites):
    edge=[x for x in bysite[site]['exit_edges'] if x['from']==origin];assert len(edge)==1 and edge[0]['exit_mask']==masks[i*n+col] and int(bool(edge[0]['issue']))==mode
 assert seen==set(bysite)
 for cc in ('gcc','clang'):
  flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];dest=out/(name+'-'+cc)
  good(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',*flags,a,'-o',dest);z=good(dest);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(owners=n,regions=k,schedule_cells=k*n*(n+3),native_lanes=2)

def expected(values):return ('start\n'+''.join(v+f'after{i}\n' for i,v in enumerate(values))+'done\n').encode()
for n,k in ((2,2),(3,3),(2,8),(8,2)):
 paths=[['/dev/zero']*n for _ in range(k)];name=f'{n}owners-{k}regions';check(name,lambda name=name,paths=paths,n=n,k=k:positive(name,paths,expected(['0\n'*(2*n)]*k)))
check('mixed',lambda:positive('mixed',[['/dev/zero','/dev/null'],['/dev/zero',str(out/'missing')],['/dev/zero',str(out)],['/dev/null','/dev/zero']],expected(['-1\n0\n0\n0\n','caught1\n','caught2\n','0\n-1\n0\n0\n'])))
check('implicit',lambda:positive('implicit',[['/dev/zero','/dev/null']]*2,expected(['-1\n0\n']*2),False))
base=source([['/dev/zero']*2]*2)
for name,s in [('nine',source([['/dev/zero']*2]*9)),('cross-region',base.replace('taking owner1_1 and owner1_0','taking owner1_1 and owner0_0')),('duplicate',base.replace('taking owner1_1 and owner1_0','taking owner1_1 and owner1_1')),('after-call',base.replace('taking owner1_1 and owner1_0\n','taking owner1_1 and owner1_0\n            show read resource byte at owner1_0\n'))]:
 def negative(name=name,s=s):
  p=out/(name+'.idiom');p.write_text(s);d=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   d.write_text('sentinel');z=run(exe,'emit',*flags,p,d);assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,negative)
raise SystemExit(not all(r['passed'] for r in rows))
