#!/usr/bin/env python3
"""Compare native lexer and namespace-merged interpolation on printable escapes."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2];exe=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'));rows=[]
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=90);return [q.returncode,q.stdout,q.stderr]
def check(name,ok,detail):rows.append({'case':name,'pass':bool(ok),'observed':detail});print(name,ok,flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);(w/'Alpha.idiom').write_text('module Alpha contains\n    export calc\n    routine calc of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n')
 # Literal-fragment escape parity. Braces must be doubled to be literals.
 def enc(ch):return '\\u{'+format(ord(ch),'x')+'}'
 text=''.join('        show interpolate "'+enc(c)*(2 if c in '{}' else 1)+'"\n' for c in map(chr,range(32,127)))
 expected=''.join(c+'\n' for c in map(chr,range(32,127)))
 for lane,extra in [('standalone',''),('merged','    import calc from Alpha\n')]:
  f=w/(lane+'.idiom');f.write_text('module Probe contains\n'+extra+'    routine main of type action implements\n'+text);q=run(exe,'run','--ownership-required',f);check(lane+' printable ASCII literal parity',q==[0,expected,''],q)
 # Every character position in a routine call, including spaces and delimiters.
 expr='{calc from A taking 4}'; body=''.join('        show interpolate "'+expr[:i]+enc(c)+expr[i+1:]+'"\n' for i,c in enumerate(expr))
 f=w/'qualified.idiom';f.write_text('module Probe contains\n    import calc from Alpha as A\n    routine main of type action implements\n'+body);q=run(exe,'run','--ownership-required',f);check('all escaped call-character positions',q==[0,'5\n'*len(expr),''],q)
 # Encoded compiler-generated identity/private export cannot bypass lookup.
 f=w/'private.idiom';f.write_text('module Probe contains\n    import calc from Alpha as A\n    routine main of type action implements\n        show interpolate "{calc from \\u{42} taking 4}"\n');target=w/'keep.c';target.write_text('KEEP\n');q=run(exe,'emit','--ownership-required',f,target);check('encoded unknown alias fails closed',q[0]==2 and target.read_text()=='KEEP\n',q)
out.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');raise SystemExit(not all(x['pass'] for x in rows))
