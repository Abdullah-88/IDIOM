#!/usr/bin/env python3
"""Mandatory multi-resource call admission, exact schedule joining, native execution."""
import json,os,re,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120)
def good(*args):
 z=run(*args);assert z.returncode==0,(args,z.stdout,z.stderr);return z

def source(paths,close=True):
 n=len(paths);s='module Probe contains\n    routine consume of type action taking '+' and '.join(f'f{i} of type FileResource' for i in range(n))+' implements\n'
 for i in range(n):s+=f'        show read resource byte at f{i}\n'
 if close:
  for i in range(n):s+=f'        show read resource close at f{i}\n'
 s+='    routine main of type action implements\n        attempt\n'
 for i,path in enumerate(paths):s+=f'            create owner{i} of type FileResource set to read resource open at {json.dumps(path)}\n'
 s+='            perform consume taking '+' and '.join(f'owner{i}' for i in reversed(range(n)))+'\n        recover taking failure of type FileResourceFailure then\n            show "caught"\n        show "done"\n';return s

def check(name,fn):
 try:extra=fn() or {};rows.append(dict(case=name,passed=True,**extra));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n')

def positive(name,paths,expected,close=True):
 n=len(paths);p=out/(name+'.idiom');p.write_text(source(paths,close));a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json');good(exe,'emit',p,a);good(exe,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes();c=a.read_text();assert c.count('idiom_rabi_enter_planned_files_staged(')==1
 good(exe,'semantic','--resource-cfg-check',p,j);r=json.loads(j.read_text());assert r['post_type_checked'] and r['executable_admission'] and r['admission_profile']=='R56-multi-file-consuming';q=r['cfg'];assert len(q['parameters'])==n and len(q['callers'])==1 and all(v['verified'] for v in q['parameters']+q['callers']) and len(q['call_phases'])==1
 plan=re.search(r'idiom_issue_resource_plan\(\(const uint64_t\[\]\)\{([^}]*)\},(\d+)\)',c);assert plan and int(plan[2])==n
 sites=[int(v) for v in plan[1].strip(',').split(',')];assert len(set(sites))==n
 sched=re.search(r'idiom_issue_resource_exit_plan\(\(const unsigned char\[\]\)\{([^}]*)\},\(const int64_t\[\]\)\{([^}]*)\},\(const unsigned char\[\]\)\{([^}]*)\},(\d+)\)',c);assert sched and int(sched[4])==n+3
 masks,origins,modes=([int(v) for v in sched[i].strip(',').split(',')] for i in (1,2,3));assert len(masks)==n*(n+3)
 bysite={b['exit_edges'][0]['acquisition_site']:b for b in q['callers'][0]['bindings']};assert set(bysite)==set(sites)
 for i,(origin,mode) in enumerate(zip(origins,modes)):
  for j,site in enumerate(sites):
   e=[x for x in bysite[site]['exit_edges'] if x['from']==origin];assert len(e)==1 and e[0]['exit_mask']==masks[i*n+j] and int(bool(e[0]['issue']))==mode,(e,masks[i*n+j]);
 for cc in ('gcc','clang'):
  flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];dest=out/(name+'-'+cc)
  good(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',*flags,a,'-o',dest);z=good(dest);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(owners=n,schedule_cells=n*(n+3),native_lanes=2)
for n in (2,3,4,8):
 paths=['/dev/zero' if i%2==0 else '/dev/null' for i in range(n)];expected=(''.join('0\n' if i%2==0 else '-1\n' for i in reversed(range(n)))+'0\n'*n+'done\n').encode();check(f'owners-{n}',lambda n=n,paths=paths,expected=expected:positive(f'owners-{n}',paths,expected))
check('implicit',lambda:positive('implicit',['/dev/zero','/dev/null'],b'-1\n0\ndone\n',False))
check('partial-open',lambda:positive('partial-open',['/dev/zero',str(out/'missing')],b'caught\ndone\n'))
check('post-read-failure',lambda:positive('post-read-failure',['/dev/zero',str(out)],b'caught\ndone\n'))
base=source(['/dev/zero']*2)
for name,s in [('duplicate',base.replace('taking owner1 and owner0','taking owner0 and owner0')),('after-call',base.replace('taking owner1 and owner0\n','taking owner1 and owner0\n            show read resource byte at owner0\n')),('before-call-close',base.replace('            perform consume','            show read resource close at owner0\n            perform consume')),('callee-after-close',base.replace('        show read resource byte at f0','        show read resource close at f0\n        show read resource byte at f0')),('wrong-type',base.replace('taking owner1 and owner0','taking owner1 and 42')),('nine',source(['/dev/zero']*9)),('nonliteral-path',base.replace('"/dev/zero"','argument at index 0',1)),('unused-owner',base.replace('            perform consume','            create extra of type FileResource set to read resource open at "/dev/zero"\n            perform consume')),('conditional-body',base.replace('        show read resource byte at f0','        if true then\n            show read resource byte at f0'))]:
 def negative(name=name,s=s):
  p=out/(name+'.idiom');p.write_text(s);d=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   d.write_text('sentinel');z=run(exe,'emit',*flags,p,d);assert z.returncode==2 and d.read_text()=='sentinel',(z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,negative)
raise SystemExit(not all(r['passed'] for r in rows))
