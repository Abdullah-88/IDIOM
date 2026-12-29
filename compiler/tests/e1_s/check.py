#!/usr/bin/env python3
"""Canonical source grammar, legacy rejection, and unchanged field semantics."""
import argparse,json,subprocess,tempfile,os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();exe=a.compiler.resolve();root=Path(__file__).resolve().parents[2];rows=[]
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_MODULE_DIAGNOSTICS':'1'}
base='''module App contains
    issue Fault carries
        property message of type string
    blueprint Pair defines
        property value of type integer
    routine main of type action implements
        create record of type Pair set to build Pair providing
            value as 7
        resources
            attempt
                raise Fault taking "recovered"
            recover taking err of type Fault then
                show message from err
                show value from record
'''
lib='''module Library contains
    export increment
    routine increment of type calculation taking n of type integer giving back integer implements
        give back n plus 1
'''
client='''module App contains
    import increment from Library as Math
    routine main of type action implements
        show increment from Math taking 41
        show "Math::increment attempt executes"
'''
with tempfile.TemporaryDirectory() as td:
 w=Path(td);src=w/'main.idiom';out=w/'program.c';(w/'Library.idiom').write_text(lib)
 def check(name,text,expected=None,diagnostic=None):
  src.write_text(text);out.write_text('KEEP\n');r=subprocess.run([exe,'emit',src,out],capture_output=True,text=True,env=env);row={'case':name,'exit':r.returncode,'stderr':r.stderr,'pass':False}
  if expected is None:row['pass']=r.returncode==2 and out.read_text()=='KEEP\n' and (diagnostic is None or diagnostic in r.stderr)
  elif r.returncode==0:
   for cc in ('gcc','clang'):
    binary=w/(cc+'-program');c=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),out,'-o',binary],capture_output=True,text=True)
    if c.returncode:row['stderr']+=c.stderr;break
    q=subprocess.run([binary],capture_output=True,text=True);row['stdout']=q.stdout
    if q.returncode or q.stdout!=expected or q.stderr:break
   else:row['pass']=True
  rows.append(row);print(name,'PASS' if row['pass'] else repr(row),flush=True)
 check('canonical-protected-resource-field',base,'recovered\n7\n')
 check('canonical-module-call-literal',client,'42\nMath::increment attempt executes\n')
 check('legacy-attempt-rejected',base.replace('attempt','attempt executes'),diagnostic='S0-P004')
 check('wrong-protected-keyword',base.replace('attempt','attempt scope executes'),diagnostic='S0-P004')
 check('wrong-resource-keyword',base.replace('resources','resource scope protects'),diagnostic='S0-P004')
 check('legacy-qualifier-rejected',client.replace('increment from Math taking','Math::increment taking'),diagnostic='E3-MOD011')
 check('dot-qualifier-rejected',client.replace('increment from Math taking','Math.increment taking'))
 check('arrow-qualifier-rejected',client.replace('increment from Math taking','Math->increment taking'))
 check('unknown-alias-rejected',client.replace('increment from Math taking','increment from Unknown taking'),diagnostic='E3-MOD011')
 check('qualification-cannot-declare-binding',client.replace('        show increment from Math taking 41','        create increment from Math of type integer set to 3\n        show increment'),diagnostic='E3C-NS002')
 check('namespace-binding-conflict',client.replace('        show increment','        create Math of type integer set to 7\n        show increment'),diagnostic='E3-MOD011')
 check('unaliased-qualifier',client.replace('Library as Math','Library').replace('increment from Math taking','increment from Library taking'),'42\nMath::increment attempt executes\n')
 check('record-property-with-import',client.replace('    routine main','    blueprint Local defines\n        property amount of type integer\n    routine main').replace('        show increment','        create local of type Local set to build Local providing\n            amount as 9\n        show amount from local\n        show increment'),'9\n42\nMath::increment attempt executes\n')
a.output.write_text(json.dumps(rows,indent=2)+'\n');print(sum(r['pass'] for r in rows),len(rows));raise SystemExit(not all(r['pass'] for r in rows))
