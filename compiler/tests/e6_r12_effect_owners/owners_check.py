#!/usr/bin/env python3
"""Native cell-to-immutable handoffs, full CFG replay and allocation faults."""
import json,os,subprocess,sys
from pathlib import Path
from joint_replay import replay
here=Path(__file__).resolve().parent;root=here.parents[1];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')];rows=[]
def run(args,rc=0):
 p=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180);assert p.returncode==rc,(args,p.returncode,p.stdout[-1000:],p.stderr[-1000:]);return p
same=(here/'same.idiom').read_text();inward=(here/'inward.idiom').read_text();outward=(here/'outward.idiom').read_text()
managed=(root/'tests/e6_n11_recovery/managed.idiom').read_text().split('    routine main')[0]+'''    routine main of type action implements
        resources
            create mutable owner of type resource Tracked set to read resource open Tracked at 10
            create snap of type Detail set to read resource payload at owner
            set owner to read resource open Tracked at 20
            create received of type resource Tracked set to read resource move at owner
            create receivedSnap of type Detail set to read resource payload at received
            set owner to read resource open Tracked at 30
            show item at index 0 in words from snap
            show item at index 0 in words from receivedSnap
            create lastSnap of type Detail set to read resource payload at owner
            show item at index 0 in words from lastSnap
        show "done"
'''
two=same.split('    routine main')[0]+'''    routine main of type action implements
        resources
            create mutable first of type resource Meter set to read resource open Meter at 1
            create mutable second of type resource Meter set to read resource open Meter at 2
            create receivedFirst of type resource Meter set to read resource move at first
            resources
                create receivedSecond of type resource Meter set to read resource transfer at second
                show read resource payload at receivedSecond
            set second to read resource open Meter at 3
            show read resource payload at receivedFirst
            show read resource payload at second
        show "done"
'''
loop=same.split('    routine main')[0]+'''    routine main of type action implements
        create mutable counter of type integer set to 1
        while counter less than 4 loop
            resources
                create mutable owner of type resource Meter set to read resource open Meter at counter
                create received of type resource Meter set to read resource move at owner
                show read resource payload at received
            set counter to counter plus 1
        show "done"
'''
positive={'same':(same,'10\n20\n30\n20\n30\ndone\n'),'inward':(inward,'10\n20\n20\n30\n30\ndone\n'),'outward':(outward,'10\n0\n20\n20\ndone\n'),'managed':(managed,'dispose\n10\n10\n20\n30\ndispose\n20\ndispose\n30\ndone\n'),'two':(two,'2\n2\n1\n3\n1\n3\ndone\n'),'loop':(loop,'1\n1\n2\n2\n3\n3\ndone\n')}
def test(name,fn):
 try:rows.append({'name':name,'passed':True,**(fn() or {})})
 except Exception as e:rows.append({'name':name,'passed':False,'error':repr(e)})
 print(rows[-1],flush=True)
for name,(src,expected) in positive.items():
 def execute(name=name,src=src,expected=expected):
  source=O/(name+'.idiom');source.write_text(src);c=O/(name+'.c');strict=O/(name+'-strict.c');graph=O/(name+'.json');run([C,'emit',source,c]);run([C,'emit','--ownership-required',source,strict]);assert c.read_bytes()==strict.read_bytes();run([C,'semantic','--ownership-required',source,graph]);r=replay(json.loads(graph.read_text()),c.read_text());forced=O/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
  for cc in ('gcc','clang'):
   for mode in ('optimized','sanitizer','forced'):
    exe=O/f'{name}-{cc}-{mode}';opts=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,forced if mode=='forced' else c,'-o',exe]);p=run([exe]);assert p.stdout==expected and not p.stderr,(p.stdout,p.stderr,expected);exe.unlink()
  return {**r,'execution_lanes':6}
 test(name,execute)
for name in ('same','inward','outward'):
 def fault(name=name):
  c=O/(name+'.c');count=0
  for cc in ('gcc','clang'):
   for index in (1,2):
    for mode in ('optimized','sanitizer'):
     exe=O/f'{name}-fault-{cc}-{index}-{mode}';opts=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,f'-DFAIL_AT={index}','-include',root/'tests/e6_native_managed/fault.h',c,'-o',exe]);p=run([exe]);assert p.stdout=='10\n20\nrollback\ndone\n' and not p.stderr,(p.stdout,p.stderr);exe.unlink();count+=1
  return {'fault_lanes':count}
 test(name+'-allocation-failure',fault)
negative={'mutable-destination':same.replace('create received of type resource','create mutable received of type resource'),'use-after-move':same.replace('                set owner to read resource open Meter at 30\n',''),'double-move':same.replace('                set owner to read resource open Meter at 30','                create other of type resource Meter set to read resource move at owner'),'wrong-frame':inward.replace('read resource transfer at owner','read resource move at owner'),'closed-source':same.replace('                create received','                show read resource close at owner\n                create received'),'wrong-promotion-receipt':outward.replace('at "owner"','at "wrong"')}
for name,src in negative.items():
 def reject(name=name,src=src):
  s=O/(name+'.idiom');s.write_text(src);c=O/(name+'.c');c.write_text('KEEP\n')
  for mode in ([],['--ownership-required']):
   p=run([C,'emit',*mode,s,c],2);assert p.stderr and c.read_text()=='KEEP\n'
  return {'negative_lanes':2}
 test(name,reject)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
