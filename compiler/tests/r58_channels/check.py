#!/usr/bin/env python3
"""Closed-world native channel grammar, FIFO and structured lifetime proof."""
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120)
def good(*args):
 z=run(*args);assert z.returncode==0,(args,z.stdout,z.stderr);return z

def source(values,capacity=1,cancel=False):
 s='''module Demo contains
    routine producer of type action taking outgoing of type channel of integer implements
'''
 for val in values:s+=f'        send {"negative " + str(-val) if val<0 else val} into outgoing\n'
 s+='''        close channel outgoing
    routine main of type action implements
'''+f'        create queue of type channel of integer set to {capacity}\n'+'''        create sender of type task handle set to start task producer taking queue
'''
 if cancel:s+='        cancel task sender\n'
 else:s+='        receive from queue\n'*len(values)
 return s+'        join task sender\n'
def check(name,fn):
 try:rows.append(dict(case=name,passed=True,**(fn() or {})));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n')
def positive(name,values,capacity,cancel):
 s=source(values,capacity,cancel);p=out/(name+'.idiom');p.write_text(s);a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json')
 good(exe,'emit',p,a);good(exe,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes()
 good(exe,'semantic','--ownership-required',p,j);r=json.loads(j.read_text());assert r['format']=='IDIOM-CHANNEL-PROFILE-1' and r['executable_admission'] and r['element_type']=='integer' and r['joined_before_destroy']
 assert r['send_count']==len(values) and r['receive_count']==(0 if cancel else len(values)) and r['capacity']==capacity and r['cancel']==cancel
 ids=[r[x] for x in ('queue_binding','producer_parameter','handle_binding','join','close')];assert len(set(ids))==len(ids) and all(isinstance(i,int) and i>0 for i in ids)
 expected=b''
 c=a.read_text();assert 'e6c_send_cancellable(' in c and 'pthread_join' in c and 'e6c_channel_destroy' in c
 for cc in ('gcc','clang'):
  flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];dest=out/(name+'-'+cc)
  good(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',*flags,a,'-o',dest);z=good(dest);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(native_lanes=2,proof=r)
for name,values,cap,cancel in [('one',[7],1,False),('fifo',[7,-3,0,2147483647,-2147483648],1,False),('capacity64',list(range(64)),64,False),('backpressure',list(range(64)),1,False),('cancel',[1,2,3],1,True),('cancel64',list(range(64)),32,True)]:
 check(name,lambda name=name,values=values,cap=cap,cancel=cancel:positive(name,values,cap,cancel))
base=source([1,2,3]);cancel=source([1,2,3],1,True)
negative={
 'wrong-type':base.replace('channel of integer','channel of string'),
 'wrong-send':base.replace('send 1 into outgoing','send 1 into queue'),
 'missing-close':base.replace('        close channel outgoing\n',''),
 'send-after-close':base.replace('close channel outgoing','close channel outgoing\n        send 4 into outgoing'),
 'double-close':base.replace('close channel outgoing','close channel outgoing\n        close channel outgoing'),
 'no-join':base.replace('        join task sender\n',''),
 'double-join':base+'        join task sender\n',
 'wrong-join':base.replace('join task sender','join task queue'),
 'under-receive':base.replace('        receive from queue\n','',1),
 'over-receive':base.replace('        join task sender','        receive from queue\n        join task sender'),
 'cancel-after-receive':base.replace('        join task sender','        cancel task sender\n        join task sender'),
 'cancel-then-receive':cancel.replace('        join task sender','        receive from queue\n        join task sender'),
 'cancel-not-blocking':source([1],1,True),
 'capacity-zero':source([1],0),
 'capacity-large':source([1],65),
 'send-out-of-range':source([2147483648]),
 'send-too-many':source(list(range(65))),
 'nonchannel-send':'module Bad contains\n    routine main of type action implements\n        send 1 into ghost\n',
 'extra-routine':base+'    routine extra of type action implements\n        show "ignored"\n',
 'export':base.replace('module Demo contains','module Demo contains\n    export producer'),
 'wrong-spawn':base.replace('producer taking queue','producer taking 1'),
 'untyped-handle':base.replace('type task handle','type integer'),
 'mutable-channel':base.replace('create queue','create mutable queue'),
 'wrong-receiver':base.replace('receive from queue','receive from sender'),
}
for name,s in negative.items():
 def reject(name=name,s=s):
  p=out/(name+'.idiom');p.write_text(s);d=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   d.write_text('sentinel');z=run(exe,'emit',*flags,p,d);assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,reject)
raise SystemExit(not all(r['passed'] for r in rows))
