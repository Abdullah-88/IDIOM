#!/usr/bin/env python3
"""Native result proof, strict/ordinary emission parity, runtime and rejection."""
import json, os, re, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; exe=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ, IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120)
def good(*args):
 z=run(*args);assert z.returncode==0,(args,z.stdout,z.stderr);return z

def source(path='/dev/zero',close=True,reads=1):
 s='''module Probe contains
    routine factory of type calculation taking n of type integer giving back FileResource implements
        resources
            create owned_file of type FileResource set to read resource open at '''+json.dumps(path)+'''
            give back owned_file
    routine main of type action implements
        show "start"
        attempt
            create result_file of type FileResource set to factory taking 0
'''
 s+='            show read resource byte at result_file\n'*reads
 if close:s+='            show read resource close at result_file\n'
 return s+'''        recover taking failure of type FileResourceFailure then
            show "caught"
        show "done"
'''
def check(name,fn):
 try:rows.append(dict(case=name,passed=True,**(fn() or {})));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n')
def positive(name,s,expected,close=True):
 p=out/(name+'.idiom');p.write_text(s);a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json')
 good(exe,'emit',p,a);good(exe,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes()
 good(exe,'semantic','--resource-cfg-check',p,j);r=json.loads(j.read_text());assert r['format']=='IDIOM-RESOURCE-RESULT-PROOF-1' and r['post_type_checked'] and r['executable_admission'] and r['admission_profile']=='R58-fresh-file-result'
 ids=[r[x] for x in ('source_binding','destination_binding','acquisition','return','call','caller','factory')];assert all(isinstance(i,int) and i>0 for i in ids) and len(set(ids))==len(ids)
 assert r['destination_slot']==0 and r['states']==[[0,0],[1,0],[0,1],[0,0]] and r['normal_explicit_close']==close
 c=a.read_text();assert f"source {r['source_binding']}, destination {r['destination_binding']}, acquisition {r['acquisition']}, return {r['return']}, call {r['call']}." in c
 assert c.count('idiom_rabi_enter_result(')==1 and c.count('idiom_rabi_return(')==1
 for cc in ('gcc','clang'):
  flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];dest=out/(name+'-'+cc)
  good(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',*flags,a,'-o',dest);z=good(dest);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(native_lanes=2,proof=r)
base=source()
for name,s,expected,close in [('explicit',base,b'start\n0\n0\ndone\n',True),('implicit',source(close=False),b'start\n0\ndone\n',False),('eof',source('/dev/null'),b'start\n-1\n0\ndone\n',True),('missing',source(str(out/'missing')),b'start\ncaught\ndone\n',True),('directory',source(str(out)),b'start\ncaught\ndone\n',True),('repeated',source(reads=4),b'start\n0\n0\n0\n0\n0\ndone\n',True),('rename',base.replace('owned_file','originFile').replace('result_file','destinationFile').replace('factory','makeFile'),b'start\n0\n0\ndone\n',True)]:
 check(name,lambda name=name,s=s,expected=expected,close=close:positive(name,s,expected,close))
negatives={
 'wrong-return':base.replace('give back owned_file','give back n'),
 'double-close':base.replace('show read resource close at result_file','show read resource close at result_file\n            show read resource close at result_file'),
 'after-close':base.replace('show read resource close at result_file','show read resource close at result_file\n            show read resource byte at result_file'),
 'nonliteral-argument':base.replace('factory taking 0','factory taking 1'),
 'callee-extra-op':base.replace('give back owned_file','show read resource byte at owned_file\n            give back owned_file'),
 'callee-close':base.replace('give back owned_file','show read resource close at owned_file\n            give back owned_file'),
 'mutable-result':base.replace('create result_file','create mutable result_file'),
 'escape':base+'        show read resource byte at result_file\n',
 'wrong-destination':base.replace('show read resource byte at result_file','show read resource byte at owned_file'),
 'second-call':base.replace('show read resource byte at result_file','create other of type FileResource set to factory taking 0\n            show read resource byte at result_file'),
 'dynamic-path':base.replace('"/dev/zero"','n'),
 'extra-module':base+'    routine unused of type action implements\n        show "extra"\n',
 'export':base.replace('module Probe contains','module Probe contains\n    export factory'),
 'wrong-handler':base.replace('recover taking failure of type FileResourceFailure then','recover taking failure of type TaskFailure then'),
 'handler-escape':base.replace('show "caught"','show read resource byte at result_file'),
}
for name,s in negatives.items():
 def negative(name=name,s=s):
  p=out/(name+'.idiom');p.write_text(s);d=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   d.write_text('sentinel');z=run(exe,'emit',*flags,p,d);assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,negative)
raise SystemExit(not all(r['passed'] for r in rows))
