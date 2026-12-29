#!/usr/bin/env python3
"""Actual native alias admission, independent ownership replay and executable lanes."""
import json,os,subprocess,sys
from pathlib import Path
from replay import replay
here=Path(__file__).resolve().parent; root=here.parents[1]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]; rows=[]
def run(args,rc=0):
 p=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180);assert p.returncode==rc,(args,p.returncode,p.stdout[-1200:],p.stderr[-1200:]);return p
def test(name,fn):
 try:rows.append({'name':name,'passed':True,**(fn() or {})})
 except Exception as e:rows.append({'name':name,'passed':False,'error':repr(e)})
 print(rows[-1],flush=True)
positive={'root':'9\n','field':'13\n','nested':'nested\nnested\nnested\n','subfield':'8\n','recovery':'3\n','loop':'6\n','shared':'shared\nafter\n'}
for name,expected in positive.items():
 def execute(name=name,expected=expected):
  source=here/(name+'.idiom');c=O/(name+'.c');strict=O/(name+'-strict.c');graph=O/(name+'.json');run([C,'emit',source,c]);run([C,'emit','--ownership-required',source,strict]);assert c.read_bytes()==strict.read_bytes();run([C,'semantic','--ownership-required',source,graph]);j=json.loads(graph.read_text());r=replay(j);assert r['named_loans']>0
  forced=O/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','idiom_gc_collect();'))
  for cc in ('gcc','clang'):
   for mode in ('optimized','sanitizer','forced'):
    exe=O/f'{name}-{cc}-{mode}';opts=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];run([cc,*flags,*opts,forced if mode=='forced' else c,'-o',exe]);p=run([exe]);assert p.stdout==expected and not p.stderr,(p.stdout,p.stderr,expected);exe.unlink()
  return {**r,'execution_lanes':6}
 test(name,execute)
root_src=(here/'root.idiom').read_text();field_src=(here/'field.idiom').read_text();shared_src=(here/'shared.idiom').read_text();recovery_src=(here/'recovery.idiom').read_text()
neg={
 'suspended-parent':(root_src.replace('                set child_loan to child_loan plus 4','                show parent_loan\n                set child_loan to child_loan plus 4'),'E6B-ALIAS001'),
 'direct-owner':(root_src.replace('            set parent_loan to parent_loan plus 2','            show number_value'),'E6B-ALIAS001'),
 'after-scope':(root_src.replace('        show number_value','        show parent_loan'),'E6B-ALIAS001'),
 'shared-child-write':(root_src.replace('                    verify reader_loan is 7','                    set reader_loan to 7'),'S0-B002'),
 'shared-field-write':(field_src.replace('exclusive parent_loan as child_loan guarding','borrow parent_loan as child_loan within'),'E6B-LOAN001'),
 'reborrow-shared':(shared_src.replace('            show reader_loan','            exclusive reader_loan as child_loan guarding\n                show child_loan'),'E6B-ALIAS001'),
 'alias-move':(root_src.replace('            set parent_loan to parent_loan plus 2','            show move parent_loan'),'E6B-ALIAS001'),
 'alias-escape':(shared_src.replace('            show reader_loan','            create escaped of type string set to reader_loan'),'E6B-ALIAS001'),
 'alias-call':(shared_src.replace('            show reader_loan','            show identity taking reader_loan'),'E6B-ALIAS001'),
 'interpolation-bypass':(root_src.replace('            set parent_loan to parent_loan plus 2','            show interpolate "{number_value}"'),'E6B-ALIAS001'),
 'unnamed-owner-reborrow':(root_src.replace('            set parent_loan to parent_loan plus 2','            borrow number_value within\n                show number_value'),'E6B-ALIAS001'),
 'duplicate-alias':(root_src.replace('as child_loan guarding','as parent_loan guarding'),'E6B-ALIAS001'),
 'alias-shadow':(root_src.replace('        exclusive number_value','        create parent_loan of type integer set to 0\n        exclusive number_value'),'E6B-ALIAS001'),
 'unknown-owner':(root_src.replace('exclusive number_value as','exclusive unknown_value as'),'S0-T003'),
 'immutable-owner':(root_src.replace('create mutable number_value','create number_value'),'S0-B004'),
 'unknown-field':(field_src.replace('exclusive left_value from','exclusive missing_value from'),'S0-T010'),
 'unresolved-nested-loan':(root_src.replace('exclusive parent_loan as child_loan guarding','exclusive unknown_value as child_loan guarding'),('E6B-ALIAS001','S0-T003')),
 'generic-optional-boundary':(root_src.replace('        create mutable number_value','        create maybe_value of type optional integer set to absent of integer\n        create mutable number_value'),'E6B-ALIAS001'),
 'protected-exclusive-boundary':(recovery_src.replace('borrow parent_loan as child_loan within','exclusive parent_loan as child_loan guarding'),'E4B-P002'),
 'unrelated-field-through-suspended-parent':(field_src.replace('                set child_loan','                show right_value from pair_value\n                set child_loan'),'E6B-ALIAS001'),
 'alias-keyword':(shared_src.replace('reader_loan','mutable'),'E6B-ALIAS001'),
 'alias-specialization-spoof':(shared_src.replace('reader_loan','fake__mono__type'),'E6B-ALIAS001'),
}
for name,(src,diagnostic) in neg.items():
 def reject(name=name,src=src,diagnostic=diagnostic):
  s=O/(name+'.idiom');s.write_text(src);c=O/(name+'.c')
  for mode in ([],['--ownership-required']):
   p=run([C,'emit',*mode,s,c],2);assert any(d in p.stderr+p.stdout for d in ((diagnostic,) if isinstance(diagnostic,str) else diagnostic)) and not c.exists(),(diagnostic,p.stdout,p.stderr)
  return {'negative_lanes':2}
 test(name,reject)
def equivalent():
 src=O/'ordinary_shared.idiom';src.write_text(shared_src.replace('borrow name_value as reader_loan within','borrow name_value within').replace('show reader_loan','show name_value'));out=O/'ordinary_shared.c';run([C,'emit',src,out]);assert out.read_bytes()==(O/'shared.c').read_bytes()
 return {'byte_identical_c99':True}
test('single-alias-manual-lowering',equivalent)
def gated():
 contract=O/'recovery.effects';out=O/'recovery-gated.c';run([C,'effects',here/'recovery.idiom',contract]);run([C,'emit','--effects',contract,'--ownership-required',here/'recovery.idiom',out]);assert out.read_bytes()==(O/'recovery.c').read_bytes()
 return {'byte_identical_effect_gated_c99':True}
test('effect-contract-compatibility',gated)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
