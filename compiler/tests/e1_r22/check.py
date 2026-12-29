#!/usr/bin/env python3
"""Decoded ASCII namespace bridge, optional/choice values, effect-marker probes."""
import argparse, json, os, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('output',type=Path);p.add_argument('--adapter-only',action='store_true');a=p.parse_args()
C=a.compiler.resolve(); P=a.parent.resolve(); O=a.output.resolve(); O.mkdir(parents=True,exist_ok=True);R=Path(__file__).resolve().parents[2]; E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
(O/'Alpha.idiom').write_text('''module Alpha contains
    export calc
    export noisy
    routine calc of type calculation taking n of type integer giving back integer implements
        give back n plus 1
    routine hidden of type calculation taking n of type integer giving back integer implements
        give back n plus 100
    routine noisy of type calculation taking n of type integer giving back integer implements
        show n
        give back n
''')
head='module Probe contains\n    import calc from Alpha as A\n    import noisy from Alpha as A\n    routine main of type action implements\n        show interpolate '
def run(*args):
 q=subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=45);return [q.returncode,q.stdout,q.stderr]
def check(name,passed,actual):
 rows.append(dict(case=name,passed=bool(passed),actual=actual));(O/'summary.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(name, 'PASS' if passed else 'FAIL',flush=True)
positive={
'escaped-delimiters':(r'"\u{7b}\u{63}alc from A taking 4\u{7d}"','5\n'),
'escaped-keywords':(r'"{calc fr\u{6f}m A tak\u{69}ng 4}"','5\n'),
'escaped-qualifier':(r'"{calc from \u{41} taking 6}"','7\n'),
'escaped-space':(r'"{calc\u{20}from A taking 4}"','5\n'),
'escaped-quote':(r'"{\u{22}hidden taking 1\u{22}}"','hidden taking 1\n'),
'escaped-doubled':(r'"\u{7b}\u{7b}hidden taking 1\u{7d}\u{7d}"','{hidden taking 1}\n'),
'raw-unicode':('"مرحبا {calc from A taking 4}"','مرحبا 5\n'),
'outer-unicode':(r'"\u{e9} {calc from A taking 4}"','é 5\n'),
'inner-escaped-quote':(r'"{\"quote: \\\"; hidden taking 1\"}"','quote: "; hidden taking 1\n'),
}
for n,(src,want) in positive.items():
 f=O/(n+'.idiom');f.write_text(head+src+'\n');q=run(C,'run','--ownership-required',f);check(n,q==[0,want,''],q)
negative={
'private-encoded':r'"{\u{68}idden taking 1}"',
'private-encoded-delimiter':r'"\u{7b}hidden taking 1}"',
'private-qualified-encoded':r'"{hidden from \u{41} taking 1}"',
'impure-encoded':r'"{n\u{6f}isy from A taking 1}"',
'bad-qualifier':r'"{calc from \u{42} taking 1}"',
'invalid-scalar':r'"\u{110000}"',
'bare-backslash':r'"{\u{5c}hidden taking 1}"',
'bad-surrogate':r'"\u{d800}"',
}
for n,src in negative.items():
 f=O/(n+'.idiom');f.write_text(head+src+'\n')
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  out=O/(n+'-'+mode+'.c');out.write_text('KEEP\n');q=run(C,'emit',*opts,f,out);check(n+' '+mode,q[0]==2 and q[1]=='' and q[2].startswith('IDIOM-S1|') and out.read_text()=='KEEP\n',q)
for f in (R/'tests/e1_r22').glob('*pure.idiom'):
 q=run(C,'run','--ownership-required',f);base=run(P,'run','--ownership-required',f);check(f.stem,q==base==[0,'42\n',''],{'candidate':q,'baseline':base})
for f in (R/'tests/e1_r22').glob('*effect.idiom'):
 for mode,opts in [('ordinary',[]),('strict',['--ownership-required'])]:
  base=run(P,'emit',*opts,f,O/(f.stem+'-'+mode+'-baseline.c'));out=O/(f.stem+'-'+mode+'.c');out.write_text('KEEP\n');q=run(C,'emit',*opts,f,out)
  if a.adapter_only:
   rows.append(dict(case=f.stem+' '+mode,passed=None,actual={'baseline':base,'candidate':q},note='Unverified native fix; R21 core used in adapter candidate'))
  else:check(f.stem+' '+mode,q[0]==2 and 'S0-P004' in q[2] and out.read_text()=='KEEP\n' and base[0]==0,{'baseline':base,'candidate':q})
(O/'summary.json').write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(sum(r['passed'] is True for r in rows),'/',sum(r['passed'] is not None for r in rows));raise SystemExit(any(r['passed'] is False for r in rows))
