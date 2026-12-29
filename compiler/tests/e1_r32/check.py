#!/usr/bin/env python3
"""Native canonical STRING token and source-span mapping regression."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]; compiler=Path(sys.argv[1]).resolve(); output=Path(sys.argv[2]); rows=[]
env=dict(os.environ, IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'), IDIOM_STDLIB_DIR=str(root/'stdlib'))
def run(*args):
    q=subprocess.run([str(compiler),*map(str,args)],env=env,capture_output=True,text=True,timeout=120)
    return [q.returncode,q.stdout,q.stderr]
def check(name,ok,data):
    rows.append(dict(case=name,passed=bool(ok),actual=data)); output.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n'); print(name, 'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as d:
    w=Path(d); (w/'Alpha.idiom').write_text('module Alpha contains\n    export calc\n    routine calc of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n    routine hidden of type calculation taking n of type integer giving back integer implements\n        give back n\n')
    pre='module Probe contains\n'; imports='    import calc from Alpha as A\n'; main='    routine main of type action implements\n'; line='        show interpolate '
    positive={
      'raw-supplementary': ('"😀𐐷𠮷 {calc from A taking 4} 🌍"','😀𐐷𠮷 5 🌍\n'),
      'encoded-supplementary':(r'"\u{1f600}\u{10437}\u{20bb7} {calc from A taking 4} \u{1f30d}"','😀𐐷𠮷 5 🌍\n'),
      'mixed-bmp':(r'"مرحبا \u{e9} {c\u{61}lc fr\u{6f}m A taking 8} 你好"','مرحبا é 9 你好\n'),
      'inner-raw-supplementary':(r'"{\"😀 hidden taking 1\"} {calc from A taking 4}"','😀 hidden taking 1 5\n'),
      'inner-encoded-supplementary':(r'"{\"\u{1f600} hidden taking 1\"} {calc from A taking 4}"','😀 hidden taking 1 5\n'),
      'literal-controls':(r'"\u{1}\u{7f}\u{8}\u{c}\n\t {calc from A taking 4}"','\x01\x7f\b\f\n\t 5\n'),
      'literal-braces':(r'"\u{7b}\u{7b}hidden taking 1\u{7d}\u{7d} {calc from A taking 4}"','{hidden taking 1} 5\n'),
      'escaped-inner-quote':(r'"{\"quote: \\\"; hidden taking 1\"} {calc from A taking 4}"','quote: "; hidden taking 1 5\n'),
    }
    for name,(template,want) in positive.items():
        f=w/(name+'.idiom'); f.write_text(pre+imports+main+line+template+'\n'); result=run('run','--ownership-required',f); check(name,result==[0,want,''],result)
    invalid=[r'"\u{0}"',r'"\u{d800}"',r'"\u{110000}"',r'"\u{}"',r'"\u{abcxyz}"',r'"\u{0000000}"',r'"\q"',r'"😀 \u{110000}"',r'"é \u{dfff}"', '"unterminated', '"raw\ttab"']
    for i,template in enumerate(invalid):
        errors=[]
        for merged in [False,True]:
            f=w/('bad'+str(i)+str(merged)+'.idiom');f.write_text(pre+(imports if merged else '')+main+line+template+'\n');out=w/'keep.c';out.write_text('KEEP\n'); q=run('emit','--ownership-required',f,out); errors.append([q,out.read_text()])
        # Same lexical identifier and scalar column. Module path adds an origin line.
        a,b=[v[0][2].splitlines()[0].split('|') for v in errors]
        check('invalid-lexical-parity-'+str(i),all(v[0][0]==2 and v[0][1]=='' and v[1]=='KEEP\n' for v in errors) and a[1:2]==b[1:2] and a[3:]==b[3:] and int(a[2])+1==int(b[2]),errors)
    for name,t in [('private-after-surrogate',r'"😀 {\u{68}idden taking 1}"'),('private-after-control',r'"\u{8} {hidden taking 1}"'),('private-qualified',r'"𐐷 {hidden from \u{41} taking 1}"'),('bare-unicode-in-expression',r'"{\u{e9} taking 1}"')]:
        f=w/(name+'.idiom');f.write_text(pre+imports+main+line+t+'\n');out=w/'keep.c';out.write_text('KEEP\n');q=run('emit','--ownership-required',f,out);check(name,q[0]==2 and q[1]=='' and out.read_text()=='KEEP\n',q)
    # Multiple independent replacements on a line must preserve original
    # scalar columns even after a supplementary character and an escaped name.
    template=r'"😀 {calc from A taking 4} {\u{68}idden taking 2}"'
    f=w/'multiple-rewrites.idiom'; f.write_text(pre+imports+main+line+template+'\n'); out=w/'keep.c';out.write_text('KEEP\n'); q=run('emit','--ownership-required',f,out)
    column=len(line+template[:template.index(r'\u{68}')])+1
    check('multiple-rewrites-original-column',q==[2,'',f'IDIOM-S1|E3-MOD010|4|{column}\n'] and out.read_text()=='KEEP\n',q)
    # Repeated templates exercise native token roots. Keep the strict
    # fixture within the existing per-routine ownership graph capacity.
    f=w/'repeated.idiom';f.write_text(pre+imports+main+''.join(line+r'"😀 \u{e9} {calc from A taking 4}"'+'\n' for _ in range(24)))
    q=run('run','--ownership-required',f);check('repeated-native-tokenization',q==[0,'😀 é 5\n'*24,''],q)
    # A library's own template must be resolved in the library's namespace.
    (w/'Beta.idiom').write_text('module Beta contains\n    import calc from Alpha as A\n    export entry\n    routine entry of type calculation taking n of type integer giving back string implements\n        give back interpolate "😀 {calc from A taking n}"\n')
    f=w/'provider-template.idiom';f.write_text(pre+'    import entry from Beta as B\n'+main+line+'"{entry from B taking 4}"\n')
    q=run('run','--ownership-required',f);check('transitive-provider-template',q==[0,'😀 5\n',''],q)
raise SystemExit(not all(r['passed'] for r in rows))
