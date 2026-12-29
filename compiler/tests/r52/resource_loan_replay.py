#!/usr/bin/env python3
"""Independent abstract lease-stack oracle for two owned Linux descriptors.
Does not inspect runtime structs or compiler-reported ownership states.
"""
import json,random,resource,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];O=Path(sys.argv[1]).resolve();O.mkdir(parents=True,exist_ok=True)
rng=random.Random(5201);traces=[]
class Model:
 def __init__(self):self.live=[True,True];self.stacks=[[],[]];self.handles={};self.frame=True;self.drops=self.visits=0;self.rows=[]
 def step(self,op,idx=0,dest=0):
  s=1
  if self.frame:
   if op==0 and self.live[idx]:
    if self.stacks[idx]:s=3
    else:self.handles[dest]=idx;self.stacks[idx].append(dest);s=0
   elif op in (1,2,3):
    owner=self.handles.get(idx)
    if owner is not None and self.live[owner] and self.stacks[owner] and self.stacks[owner][-1]==idx:
     s=0
     if op==1:
      if len(self.stacks[owner])==16:s=3
      else:self.handles[dest]=owner;self.stacks[owner].append(dest)
     elif op==2:self.visits+=1
     else:self.stacks[owner].pop()
   elif op in (4,6) and self.live[idx]:
    if self.stacks[idx]:s=3
    else:self.live[idx]=False;self.drops+=1;s=0
   elif op==5:
    if any(self.stacks):s=3
    else:self.drops+=sum(self.live);self.live=[False,False];self.frame=False;s=0
  self.rows.append((op,idx,dest,s,self.drops,self.visits))
 def close(self):
  for stack in self.stacks:
   while stack:self.step(3,stack[-1])
  self.step(5);assert self.drops==2 and not self.frame
  traces.append(self.rows)
# Deliberately exercise maximum depth, parent suspension, stale handles, independent owners.
m=Model();m.step(0,0,1);m.step(0,1,2)
for i in range(3,18):m.step(1,m.stacks[0][-1],i)
m.step(1,m.stacks[0][-1],18);m.step(2,1);m.step(3,1);m.step(5);m.step(6,0);m.step(2,2);m.close()
for _ in range(400):
 m=Model()
 for j in range(1,41):
  op=rng.choices(range(7),[3,3,4,4,1,1,1])[0]
  if op in (0,4,6):idx=rng.randrange(2)
  elif op in (1,2,3):
   active=[s[-1] for s in m.stacks if s];idx=rng.choice(active) if active and rng.random()<.6 else rng.randrange(j)
  else:idx=0
  m.step(op,idx,j)
 m.close()
data=str(len(traces))+'\n'+''.join(str(len(t))+'\n'+''.join(' '.join(map(str,row))+'\n' for row in t) for t in traces);(O/'traces.txt').write_text(data)
rows=[]
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 for shared in (False,True):
  exe=O/(cc+('-shared' if shared else '-header'));args=[cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',str(R/'bootstrap/user_runtime'),str(Path(__file__).with_name('resource_loan_driver.c'))]
  if shared:args+=['-DSHARED_ABI',str(R/'bootstrap/user_runtime/idiom_shared_runtime.c')]
  subprocess.run(args+['-o',str(exe)],check=True,capture_output=True,timeout=120)
  def limit():resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
  p=subprocess.run([str(exe)],input=data.encode(),capture_output=True,timeout=60,preexec_fn=limit)
  expected=f'PASS {len(traces)} scenarios {sum(map(len,traces))} transitions\n'.encode();row=dict(lane=exe.name,passed=p.returncode==0 and p.stdout==expected and not p.stderr,stdout=p.stdout.decode(),stderr=p.stderr.decode());rows.append(row);print(row,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert row['passed'],row
