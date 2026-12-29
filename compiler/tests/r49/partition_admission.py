#!/usr/bin/env python3
"""Exercise changed resource-heavy unit ceilings, not just scratch allocation.
The old compiler is the control. Existing whole-graph and local limits remain.
"""
import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; old,new=map(lambda x:Path(x).resolve(),sys.argv[1:3]); O=Path(sys.argv[3]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
rows=[]
def run(c,*args):return subprocess.run([str(c),*map(str,args)],capture_output=True,env=E,timeout=120)
def ck(name,ok,p=None):
 rows.append({'case':name,'passed':bool(ok),'returncode':None if p is None else p.returncode,'stderr':None if p is None else p.stderr.decode(errors='replace')});(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name, bool(ok), flush=True)
def source(counts,bad=False):
 s=['module PartitionAdmission contains']
 for i,n in enumerate(counts):
  s+=[f'    routine work{i} of type calculation taking seed of type integer giving back integer implements']
  s += [f'        create v{j} of type integer set to seed plus {j}' for j in range(n-1)]
  s += [f'        give back v{n-2}' if n>1 else '        give back seed']
 s+=['    routine fileRead of type action taking ignored of type integer implements','        attempt','            create inputFile of type FileResource set to read resource open at "/dev/zero"','            show read resource byte at inputFile','            show read resource close at inputFile']
 if bad:s+=['            show read resource byte at inputFile']
 s+=['        recover taking err of type FileResourceFailure then','            verify false','    routine main of type action implements','        perform fileRead taking 0']
 s += [f'        show work{i} taking 5' for i in range(len(counts))]
 return '\n'.join(s)+'\n'
def test(name,counts,bad=False,code=None):
 src=O/(name+'.idiom');src.write_text(source(counts,bad));out=src.with_suffix('.c');out.write_text('KEEP\n');q=run(old,'emit','--ownership-required',src,out);ck(name+' baseline rejects',q.returncode==2 and b'E6B-ADM002' in q.stderr and out.read_text()=='KEEP\n',q)
 q=run(new,'emit','--ownership-required',src,out)
 if code:
  ck(name+' candidate rejects',q.returncode==2 and code.encode() in q.stderr and out.read_text()=='KEEP\n',q);return
 ck(name+' candidate emits',q.returncode==0 and out.read_text()!='KEEP\n',q)
 if q.returncode:return
 ordinary=O/(name+'-ordinary.c');q=run(new,'emit',src,ordinary);ck(name+' ordinary parity',q.returncode==0 and out.read_bytes()==ordinary.read_bytes(),q)
 expected=('0\n0\n'+''.join(str(5+(n-2) if n>1 else 5)+'\n' for n in counts)).encode()
 for cc,opts in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);q=run(cc,'-std=c99','-pedantic-errors','-pthread',*opts,'-I',R/'bootstrap/user_runtime',out,'-o',exe);ck(name+' '+cc+' build',q.returncode==0,q)
  if q.returncode==0:
   q=run(exe);ck(name+' '+cc+' run',q.returncode==0 and q.stdout==expected and not q.stderr,q)
test('many-bindings',[30]*10)
test('invalid-large',[30]*10,True,'E6R-OWN002')
test('local-overflow',[65],False,'E6B-ADM002')
assert all(x['passed'] for x in rows),rows
