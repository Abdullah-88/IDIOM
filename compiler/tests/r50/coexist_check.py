import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];old,new=map(lambda x:Path(x).resolve(),sys.argv[1:3]);O=Path(sys.argv[3]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=120)
def ck(name,ok,p):
 rows.append(dict(case=name,passed=bool(ok),rc=p.returncode,stderr=p.stderr.decode(errors='replace')[:1000]));print(name,bool(ok),flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
base=Path(__file__).with_name('coexist.idiom').read_text()
variants={'separate':(base,b'15\n'),'caller-iterator':(base[:base.index('    routine main')]+'''    routine main of type action implements
        create mutable paths of type list of string set to empty list of string
        append "/dev/zero" into paths
        append "/nonexistent-idiom-file" into paths
        for every itemPath of type string in paths loop
            show fileRead taking itemPath
''',b'0\n-2\n')}
for name,(src,want) in variants.items():
 p=O/(name+'.idiom');p.write_text(src);c=p.with_suffix('.c');c.write_text('KEEP\n');q=run(old,'emit','--ownership-required',p,c);ck(name+' R49 fence',q.returncode==2 and b'E6B-ADM001' in q.stderr and c.read_text()=='KEEP\n',q)
 q=run(new,'emit','--ownership-required',p,c);ck(name+' R50 admission',q.returncode==0,q);assert q.returncode==0,q.stderr
 o=O/(name+'-ordinary.c');q=run(new,'emit',p,o);ck(name+' parity',q.returncode==0 and o.read_bytes()==c.read_bytes(),q)
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);q=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);ck(name+' '+cc+' build',q.returncode==0,q);assert q.returncode==0,q.stderr
  q=run(exe);ck(name+' '+cc+' execution',q.returncode==0 and q.stdout==want and not q.stderr,q)
# Retain same-routine exclusion and reject use-after-close even with unrelated iterator.
for name,src,code in [('mixed',base.replace('        attempt','        create mutable nums of type list of integer set to empty list of integer\n        append 1 into nums\n        for every n of type integer in nums loop\n            show n\n        attempt',1),'E6B-ADM001'),('invalid',base.replace('            give back value','            show read resource byte at coexFile\n            give back value',1),'E6R-OWN002')]:
 p=O/(name+'.idiom');p.write_text(src);c=p.with_suffix('.c');c.write_text('KEEP\n');q=run(new,'emit','--ownership-required',p,c);ck(name+' rejection',q.returncode==2 and code.encode() in q.stderr and c.read_text()=='KEEP\n',q)
assert all(r['passed'] for r in rows),rows
