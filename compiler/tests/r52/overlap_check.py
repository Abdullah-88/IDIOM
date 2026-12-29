#!/usr/bin/env python3
"""Experimental overlapping-region candidate: resource-free direct iterator subtree only."""
import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];old,new=map(lambda p:Path(p).resolve(),sys.argv[1:3]);O=Path(sys.argv[3]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=120)
def ck(n,p,ok):
 rows.append(dict(case=n,passed=bool(ok),rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:100],stderr=p.stderr.decode(errors='replace')[:1000]));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows[-1],flush=True);assert ok,rows[-1]
base='''module Overlap contains
    routine main of type action implements
        create mutable nums of type list of integer set to empty list of integer
        append 2 into nums
        append 3 into nums
        create mutable total of type integer set to 0
        attempt
            create ownedFile of type FileResource set to read resource open at "/dev/zero"
'''
loop='''            for every n of type integer in nums loop
                set total to total plus n
'''
end='''            show read resource byte at ownedFile
            show read resource close at ownedFile
        recover taking failure of type FileResourceFailure then
            set total to total plus 10
        show total
'''
for name,s,w in [('live',base+loop+end,b'0\n0\n5\n'),('break',base+loop+'                break\n'+end,b'0\n0\n2\n'),('continue',base+loop+'                continue\n'+end,b'0\n0\n5\n'),('failed-open',base.replace('/dev/zero','/no-such-idiom-r52-file')+loop+end,b'10\n'),('closed-before',base+'            show read resource close at ownedFile\n'+loop+end.replace('            show read resource byte at ownedFile\n            show read resource close at ownedFile\n',''),b'0\n5\n'),('implicit-cleanup',base+loop+end.replace('            show read resource close at ownedFile\n',''),b'0\n5\n')]:
 src=O/(name+'.idiom');src.write_text(s);c=src.with_suffix('.c');c.write_text('KEEP\n');p=run(old,'emit','--ownership-required',src,c);ck(name+' release fence',p,p.returncode==2 and b'E6B-ADM001' in p.stderr and c.read_text()=='KEEP\n')
 p=run(new,'emit','--ownership-required',src,c);ck(name+' candidate admission',p,p.returncode==0)
 ordinary=O/(name+'-ordinary.c');p=run(new,'emit',src,ordinary);ck(name+' parity',p,p.returncode==0 and ordinary.read_bytes()==c.read_bytes())
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);p=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);ck(name+' '+cc+' build',p,p.returncode==0)
  p=run(exe);ck(name+' '+cc+' run',p,p.returncode==0 and p.stdout==w and not p.stderr)
negative={
 'read-in-iterator':(base+loop+'                show read resource byte at ownedFile\n'+end,('E6B-ADM001','E6R-SCOPE001')),
 'close-in-iterator':(base+loop+'                show read resource close at ownedFile\n'+end,('E6B-ADM001','E6R-SCOPE001','E6R-OWN002')),
 'nested-iterator':(base+loop+'                for every m of type integer in nums loop\n                    show m\n'+end,'E6B-ADM001'),
 'use-after-close':(base+'            show read resource close at ownedFile\n'+loop+end,'E6R-OWN002'),
 'resource-in-iterator':('''module Overlap contains
    routine main of type action implements
        create mutable nums of type list of integer set to empty list of integer
        append 2 into nums
        for every n of type integer in nums loop
            attempt
                create ownedFile of type FileResource set to read resource open at "/dev/zero"
                show read resource close at ownedFile
            recover taking failure of type FileResourceFailure then
                show 0
''','E6B-ADM001')}
for name,(s,code) in negative.items():
 src=O/(name+'.idiom');src.write_text(s);c=src.with_suffix('.c');c.write_text('KEEP\n');p=run(new,'emit','--ownership-required',src,c);ck(name+' rejection',p,p.returncode==2 and any(c.encode() in p.stderr for c in ((code,) if isinstance(code,str) else code)) and c.read_text()=='KEEP\n')
