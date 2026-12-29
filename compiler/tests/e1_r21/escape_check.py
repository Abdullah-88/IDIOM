#!/usr/bin/env python3
"""Module-template escaping: preserve harmless text; reject encoded syntax injection."""
import argparse,json,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();c=a.compiler.resolve();o=a.output.resolve();o.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parents[2]
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
(o/'Alpha.idiom').write_text('module Alpha contains\n    export calc\n    routine calc of type calculation taking n of type integer giving back integer implements\n        give back n plus 1\n    routine hidden of type calculation taking n of type integer giving back integer implements\n        give back n plus 100\n')
head='module Probe contains\n    import calc from Alpha as A\n    routine main of type action implements\n        show interpolate '
positive={
 'outer-unicode':('"\\u{e9}"','é\n'),
 'outer-scalar':('"\\u{1f600} {calc from A taking 4}"','😀 5\n'),
 'inner-quote':(json.dumps('{"quote: \\"; calc from A taking 7; 😀"}',ensure_ascii=False),'quote: "; calc from A taking 7; 😀\n'),
 'inner-escaped-scalar':(json.dumps('{"\\u{1f600}"}'),'😀\n'),
 'raw-unicode':(json.dumps('مرحبا {calc from A taking 4}',ensure_ascii=False),'مرحبا 5\n'),
 'literal-braces':('"{{hidden taking 1}} {calc from A taking 4}"','{hidden taking 1} 5\n'),
}
negative={'encoded-brace':'"\\u{7b}hidden taking 1}"','encoded-identifier':'"{\\u{68}idden taking 1}"','encoded-quote':'"{\\u{22}hidden taking 1\\u{22}}"','encoded-backslash':'"{\\u{5c}hidden taking 1}"','bad-scalar':'"\\u{110000}"','private':'"{hidden taking 1}"'}
rows=[]
for n,(literal,expected) in positive.items():
 f=o/(n+'.idiom');f.write_text(head+literal+'\n');q=subprocess.run([c,'run','--ownership-required',f],env=env,capture_output=True,text=True,timeout=60);rows.append(dict(case=n,passed=(q.returncode,q.stdout,q.stderr)==(0,expected,''),actual=[q.returncode,q.stdout,q.stderr],expected=expected))
for n,literal in negative.items():
 f=o/(n+'.idiom');f.write_text(head+literal+'\n');dest=o/(n+'.c');dest.write_text('KEEP\n');q=subprocess.run([c,'emit','--ownership-required',f,dest],env=env,capture_output=True,text=True,timeout=60);rows.append(dict(case=n,passed=q.returncode==2 and not q.stdout and q.stderr.startswith('IDIOM-S1|') and dest.read_text()=='KEEP\n',actual=[q.returncode,q.stdout,q.stderr]))
(o/'summary.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n');print(sum(r['passed'] for r in rows),len(rows));raise SystemExit(not all(r['passed'] for r in rows))
