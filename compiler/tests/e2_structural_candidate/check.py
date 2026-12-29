#!/usr/bin/env python3
"""Positive symbolic optionals and negative template/keyword cases; no false-pass gap oracle."""
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();exe=a.compiler.resolve();a.output.mkdir(parents=True,exist_ok=False);root=Path(__file__).resolve().parents[2];rows=[]
expected={'wrap':'41\n','absent':'absent\n','match':'42\n9\n','record':'managed\n'}
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
def run(cmd):
 q=subprocess.run([str(x) for x in cmd],capture_output=True,text=True,timeout=120,env=env);return {'exit':q.returncode,'stdout':q.stdout,'stderr':q.stderr}
def record(name,passed,obs):
 rows.append(dict(case=name,passed=passed,observed=obs));print(name,'PASS' if passed else 'FAIL',obs if not passed else '',flush=True)
def positive(name,s,wanted,source=None):
 src=source if source is not None else a.output/(name+'.idiom')
 if source is None: src.write_text(s)
 c=a.output/(name+'.c');r=run([exe,'emit',src,c]);record(name+'-emit',r['exit']==0,r)
 if r['exit']:return
 forced=a.output/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for lane,cc,opt in [('gcc','gcc',['-O2']),('clang-san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer']),('forced','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  b=a.output/(name+'-'+lane);r=run([cc,*flags,*opt,forced if lane=='forced' else c,'-o',b]);record(name+'-'+lane+'-build',r['exit']==0,r)
  if not r['exit']:
   z=run([b]);record(name+'-'+lane+'-run',z['exit']==0 and z['stdout']==wanted and not z['stderr'],z);b.unlink()
def negative(name,s):
 src=a.output/(name+'.idiom');src.write_text(s);c=a.output/(name+'.c');c.write_text('KEEP\n');r=run([exe,'emit',src,c]);record(name,r['exit']==2 and bool(r['stderr']) and c.read_text()=='KEEP\n',r)
for name,wanted in expected.items():positive(name,(root/'tests/e2_symbolic_reconciliation'/(name+'.idiom')).read_text(),wanted)
fixture=root/'tests/e2_structural_candidate/fixtures'
for name,wanted in {'multiple':'7\n9\n11\ntext\n','nested':'nested\n','list':'list\n','modules/Start':'45\n'}.items():
 positive(name.replace('/','-'),None,wanted,fixture/(name+'.idiom'))
# The recursive fixture is an explicit acceptance probe, not assumed conformance.
positive('recursive',None,'17\n',fixture/'recursive.idiom')
# Each scalar optional family must be emitted only once across different generic routines and direct constructors.
c=a.output/'multiple.c'
if c.exists():
 text=c.read_text(); counts={typ:len(re.findall(r'} idiom_record_e2internal_Optional__mono__'+typ+r';',text)) for typ in ('integer','string')}
 record('canonical-specialization-deduplication',counts=={'integer':1,'string':1},counts)
base='module KeywordProbe contains\n    routine main of type action implements\n'
positive('literal-not',base+'        if "not" is "not" then\n            show "not"\n','not\n')
positive('keyword-values',base+'        show "DEDENT"\n        show "then"\n        show "attempt"\n        show "WORD"\n','DEDENT\nthen\nattempt\nWORD\n')
for name,s in {'quoted-routine-kind':'module KeywordProbe contains\n    routine main of type "action" implements\n        show 1\n','quoted-module':'"module" KeywordProbe contains\n    routine main of type action implements\n        show 1\n','quoted-statement':base+'        "show" 1\n','quoted-type':base+'        create x of type "integer" set to 1\n','quoted-then':base+'        if true "then"\n            show 1\n','quoted-protects':base+'        attempt scope "protects"\n            show 1\n        recover taking err of type FileReadFailure then\n            show 2\n','wrong-generic-payload':(root/'tests/e2_symbolic_reconciliation/wrap.idiom').read_text().replace('present of T taking x','present of T taking 42'),'wrong-concrete-payload':base+'        create x of type optional string set to present of string taking 42\n','type-growing-cycle':'module GrowingOptional contains\n    blueprint Node generic over T defines\n        property child of type optional Node of list of T\n    routine main of type action implements\n        show 1\n','unbound-type':base+'        create x of type optional T set to absent of T\n'}.items():negative(name,s)
resource=(root/'tests/e6_n11_recovery/scalar.idiom').read_text().replace('            attempt','            create opt of type optional integer set to present of integer taking 7\n            match opt with\n                when present of integer as value then\n                    show value\n                when absent of integer then\n                    show "absent"\n            attempt')
positive('concrete-resource-compatibility',resource,'7\n41\n41\n41\ndone\n')
positive('concrete-variant-compatibility',base+'        create opt of type optional integer set to choice PresentInteger taking 42\n        match opt with\n            when PresentInteger as n then\n                show n\n            when AbsentInteger then\n                show "absent"\n','42\n')
(a.output/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
