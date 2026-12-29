#!/usr/bin/env python3
"""R27 local text accumulator checks. Usage: compiler baseline R26-repo output."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('baseline',type=Path);p.add_argument('root',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
C=a.compiler.resolve(); B=a.baseline.resolve(); R=a.root.resolve(); O=a.out.resolve(); O.mkdir(parents=True,exist_ok=True); F=Path(__file__).resolve().parent
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'); rows=[]
def run(*args):
 q=subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=90);return [q.returncode,q.stdout,q.stderr]
def check(name,passed,actual):
 rows.append(dict(case=name,passed=bool(passed),actual=actual));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if passed else 'FAIL',flush=True)
for n,want in {'local-buffer':'old:41/new:42\n','direct-buffer':'alpha\nbeta\n','loop-buffer':'7;8;\n','import-buffer':'value=9\n'}.items():
 f=F/(n+'.idiom');c=O/(n+'.c');s=O/(n+'-strict.c');old=O/(n+'-old.c')
 q=run(B,'emit',f,old);check(n+' baseline rejection',q[0]==2 and 'S0-P004' in q[2],q)
 q=run(C,'emit',f,c);check(n+' ordinary emit',q==[0,'',''],q)
 r=run(C,'emit','--ownership-required',f,s);check(n+' strict emission parity',r==[0,'',''] and c.exists() and s.read_bytes()==c.read_bytes(),r)
 if q[0]!=0:continue
 for name,cc,flags in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(n+'-'+name);q=run(cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);check(n+' '+name+' build',q[0]==0,q)
  if q[0]==0:
   q=run(exe);check(n+' '+name+' output',q==[0,want,''],q)
negative={'effect-buffer':'S0-P004|8|14','transitive-effect':'S0-P004|10|14','parameter-buffer':'S0-P004|6|14','return-buffer':'S0-P004|7|14','wrong-read':'S0-T004|4|14','immutable-buffer':'S0-P004|6|14'}
for n,code in negative.items():
 f=F/(n+'.idiom')
 for label,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+label+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,f,c);check(n+' '+label+' rejected',q==[2,'','IDIOM-S1|'+code+'\n'] and c.read_text()=='KEEP\n',q)
print(sum(x['passed'] for x in rows),'/',len(rows),flush=True);raise SystemExit(not all(x['passed'] for x in rows))
