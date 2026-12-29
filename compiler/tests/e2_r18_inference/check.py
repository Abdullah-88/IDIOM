#!/usr/bin/env python3
"""Test inference and existing exhaustiveness/ownership rejection on native candidates."""
import argparse,json,os,re,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2];F=R/'tests/e1_e5_r17';rows=[]
env=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=180);return q.returncode,q.stdout,q.stderr
def ck(n,b,detail=None):
 rows.append(dict(case=n,passed=bool(b),detail=detail));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(n,'PASS' if b else 'FAIL',detail if not b else '',flush=True)
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime']
def infer(src):
 return re.sub(r'(?<= as )(label|number|enabled|value|numbers) of type (?:list of integer|integer|string|boolean)',r'\1',src)
pat=infer((F/'pattern.idiom').read_text());managed=infer((F/'managed_pattern.idiom').read_text());optional=infer((F/'optional_pattern.idiom').read_text());imported=infer((F/'modules/main.idiom').read_text());(O/'Payloads.idiom').write_text((F/'modules/Payloads.idiom').read_text())
pos={'inferred':(pat,'hello\n42\ntrue\nmissing\n'),'managed':(managed,'2\n10\n20\nmanaged\n'),'optional':(optional,'99\n'),'imported':(imported,'imported\n73\ntrue\n'),'explicit':((F/'pattern.idiom').read_text(),'hello\n42\ntrue\nmissing\n'),'mixed':(pat.replace('amount as number','amount as number of type integer',1),'hello\n42\ntrue\nmissing\n')}
for n,(src,want) in pos.items():
 s=O/(n+'.idiom');s.write_text(src);c=O/(n+'.c');q=run(C,'emit',s,c);ck(n+'-emit',q[0]==0,q)
 if q[0]:continue
 strict=O/(n+'-strict.c');q=run(C,'emit','--ownership-required',s,strict);ck(n+'-strict',q[0]==0 and strict.read_bytes()==c.read_bytes(),q)
 for lane,cc,opts in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  b=O/(n+'-'+lane);q=run(cc,*flags,*opts,c,'-o',b);ck(n+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run(b);ck(n+'-'+lane+'-run',q==(0,want,''),{'observed':q,'expected':want})
neg={'unknown-field':pat.replace('labelText as label','unknownField as label',1),'wrong-explicit':pat.replace('labelText as label','labelText as label of type integer',1),'dup-field':pat.replace('amount as number','labelText as number',1),'dup-name':pat.replace('flag as enabled','flag as number',1),'non-record':pat.replace('flag as enabled','flag as (amount as enabled)',1),'out-of-scope':pat+'        show label\n','missing-arm':pat.replace('            when Missing from Packet then\n                show "missing"\n','',1),'compiler-private':pat.replace('labelText as label','e2internal_tag as label',1),'malformed-type':pat.replace('labelText as label','labelText as label of integer',1)}
for n,src in neg.items():
 s=O/(n+'.idiom');s.write_text(src)
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  c=O/(n+'-'+mode+'.c');c.write_text('KEEP\n');q=run(C,'emit',*opts,s,c);ck(n+'-'+mode,q[0]==2 and c.read_text()=='KEEP\n',q)
print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
