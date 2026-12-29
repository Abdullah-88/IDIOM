#!/usr/bin/env python3
"""Bounded same-routine disjoint regions: compare old and proposed compilers."""
import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];old,new=map(lambda p:Path(p).resolve(),sys.argv[1:3]);O=Path(sys.argv[3]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=120)
def check(n,p,ok):
 rows.append(dict(case=n,passed=bool(ok),rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:100],stderr=p.stderr.decode(errors='replace')[:1000]));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows[-1],flush=True)
base='''module Disjoint contains
    routine main of type action implements
        create mutable nums of type list of integer set to empty list of integer
        append 2 into nums
        append 3 into nums
        create mutable total of type integer set to 0
'''
loop='''        for every n of type integer in nums loop
            set total to total plus n
'''
resource='''        attempt
            create ownedFile of type FileResource set to read resource open at "/dev/zero"
            create value of type integer set to read resource byte at ownedFile
            show read resource close at ownedFile
            set total to total plus value
        recover taking failure of type FileResourceFailure then
            set total to total plus 10
'''
end='        show total\n'
for name,s,want in [('before',base+loop+resource+end,b'0\n5\n'),('after',base+resource+loop+end,b'0\n5\n'),('recover',base+resource.replace('/dev/zero','/no-such-idiom-r51-file')+loop+end,b'15\n'),('break',base+loop.replace('            set total to total plus n','            set total to total plus n\n            break')+resource+end,b'0\n2\n')]:
 src=O/(name+'.idiom');src.write_text(s);c=src.with_suffix('.c');c.write_text('KEEP\n');p=run(old,'emit','--ownership-required',src,c);check(name+' old fence',p,p.returncode==2 and b'E6B-ADM001' in p.stderr and c.read_text()=='KEEP\n')
 p=run(new,'emit','--ownership-required',src,c);check(name+' proposed admission',p,p.returncode==0)
 if p.returncode:continue
 ordinary=O/(name+'-ordinary.c');p=run(new,'emit',src,ordinary);check(name+' parity',p,p.returncode==0 and ordinary.read_bytes()==c.read_bytes())
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);p=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);check(name+' '+cc+' build',p,p.returncode==0)
  if p.returncode==0:p=run(exe);check(name+' '+cc+' run',p,p.returncode==0 and p.stdout==want and not p.stderr)
negative={'nested':base+resource.replace('            show read resource close at ownedFile','            for every n of type integer in nums loop\n                show n\n            show read resource close at ownedFile')+end,'resource-in-loop':base+loop+''.join('    '+l+'\n' for l in resource.rstrip().splitlines())+end,'use-after-close':base+loop+resource.replace('            set total to total plus value','            show read resource byte at ownedFile')+end}
for name,s in negative.items():
 src=O/(name+'.idiom');src.write_text(s);c=src.with_suffix('.c');c.write_text('KEEP\n');p=run(new,'emit','--ownership-required',src,c);code=b'E6R-OWN002' if name=='use-after-close' else b'E6B-ADM001';check(name+' rejection',p,p.returncode==2 and code in p.stderr and c.read_text()=='KEEP\n')
assert all(r['passed'] for r in rows),rows
