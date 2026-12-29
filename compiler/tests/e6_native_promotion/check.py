#!/usr/bin/env python3
"""Native bounded custom promotion: positive execution, strict admission, exact CFG and fault/mutation qualification."""
import argparse,concurrent.futures,json,os,re,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
a=argparse.ArgumentParser();a.add_argument('compiler',type=Path);a.add_argument('output',type=Path);a.add_argument('--delayed-receipts',action='store_true');a.add_argument('--total-receipts',action='store_true');a=a.parse_args();a.output.mkdir(parents=True,exist_ok=False);compiler=a.compiler.resolve()
env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(ROOT/'bootstrap/user_runtime')]
base=(HERE/'managed.idiom').read_text();head=base.split('    routine main')[0]
scalar=(ROOT/'tests/e6_native_managed/transfer_multihop.idiom').read_text().split('    routine main')[0]
def src(name,text):
 p=a.output/(name+'.idiom');p.write_text(text);return p
def run(cmd,rc=0,extra=None):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,timeout=180,env={**env,**(extra or {})});assert p.returncode==rc,(cmd,p.returncode,p.stdout[-800:],p.stderr[-1000:]);return p

def compile_run(name,c,expected,cc,mode='normal',extra=(),rc=0):
 ex=a.output/(name+'-'+cc+'-'+mode);opts=['-O2'] if mode=='normal' else ['-fsanitize=address,undefined','-fno-omit-frame-pointer','-g','-no-pie'];run([cc,*flags,*opts,*extra,c,'-o',ex]);p=run([ex],rc,{'ASAN_OPTIONS':'detect_leaks=0:halt_on_error=1'} if rc else None);ex.unlink()
 if rc:assert b'IDIOM-PANIC' in p.stderr or p.stderr, p.stderr
 else:assert p.stdout.decode()==expected and not p.stderr,(p.stdout,p.stderr,expected)

def positive(name,text,expected):
 source=src(name,text);c=a.output/(name+'.c');strict=a.output/(name+'-strict.c');j=a.output/(name+'.json');run([compiler,'emit',source,c]);run([compiler,'emit','--ownership-required',source,strict]);assert c.read_bytes()==strict.read_bytes();run([compiler,'semantic','--ownership-required',source,j]);g=json.loads(j.read_text())['operation_cfg'];slots={s['site']:s for e in g['resource_cleanup_edges'] for s in e['typed_acquisitions']};promos=[s for s in slots.values() if 'promotion_from' in s];assert promos
 generated=c.read_text();assert len(re.findall(r'idiom_custom_promote_planned\(',generated))==len(promos)
 # Every paired destination has an exact typed source, reservation, staging token, and
 # exceptional edge preserving the source while leaving destination absent.
 for p in promos:
  source_slot=slots[p['promotion_from']];assert p['nominal_type']==source_slot['nominal_type'];dest=p['site'];origin=re.search(r'idiom_issue_note_origin\(_idiom_issue_frame_mark, (\d+)\), \(idiom_promoted_'+str(dest)+r' = idiom_custom_promote_planned',generated);assert origin, dest;origin=int(origin.group(1));assert f'idiom_issue_custom_promotion_plan({dest}, {source_slot["site"]})' in generated
  checked=set()
  for e in g['resource_cleanup_edges']:
   if e['from']!=origin or e['issue']!='FileResourceFailure':continue
   order=[s['site'] for s in e['typed_acquisitions']];vectors=[v['vector'] for v in g['resource_cleanup_vectors'] if v['from']==origin and v['scope']==e['scope'] and v['to']==e['to'] and v['issue']==e['issue']];assert vectors or not order
   for site,value in [(dest,'1'),(source_slot['site'],'2')]:
    if site in order:assert all(v[order.index(site)]==value for v in vectors),(site,vectors);checked.add(site)
  assert checked=={dest,source_slot['site']},checked
 forced=a.output/(name+'-forced.c');forced.write_text(generated.replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for cc in ['gcc','clang']:
  for mode in ['normal','sanitizer','forced']:compile_run(name,forced if mode=='forced' else c,expected,cc,mode)
 return {'source_execution_lanes':6,'promotions':len(promos),'rollback_projections':2*len(promos)}
normal='construct\nconstruct\n0\n41\n41\nparent done\ndispose\n41\n41\ndispose\n55\n55\ndone\n'
post=base.replace('                show "parent done"','                create failure of type BufferResource set to read resource allocate at 16777217\n                show "parent done"')
multihop=scalar+'''    routine main of type action implements
        resources
            resources
                resources
                    create inner_owner of type resource Meter set to read resource open Meter at 7
                    show read resource promote at inner_owner
                create middle_owner of type resource Meter set to read resource receive Meter at "inner_owner"
                show read resource payload at middle_owner
                show read resource promote at middle_owner
            create outer_owner of type resource Meter set to read resource receive Meter at "middle_owner"
            show read resource payload at outer_owner
        show "done"
'''
roundtrip=scalar+'''    routine main of type action implements
        resources
            create first_owner of type resource Meter set to read resource open Meter at 7
            resources
                create child_owner of type resource Meter set to read resource transfer at first_owner
                show read resource promote at child_owner
            create last_owner of type resource Meter set to read resource receive Meter at "child_owner"
            show read resource payload at last_owner
        show "done"
'''
two=scalar+'''    routine main of type action implements
        resources
            resources
                create first_child of type resource Meter set to read resource open Meter at 7
                show read resource promote at first_child
            create first_parent of type resource Meter set to read resource receive Meter at "first_child"
            resources
                create second_child of type resource Meter set to read resource open Meter at 9
                show read resource promote at second_child
            create second_parent of type resource Meter set to read resource receive Meter at "second_child"
            show read resource payload at first_parent
            show read resource payload at second_parent
        show "done"
'''
move=base.replace('                    show read resource promote at child_owner','                    create moved_owner of type resource Tracked set to read resource move at child_owner\n                    show read resource promote at moved_owner').replace('at "child_owner"','at "moved_owner"')
cases=[('managed',base,normal),('postcommit',post,'construct\nconstruct\n0\n41\n41\ndispose\n41\n41\ndispose\n55\n55\nrecovered\ndone\n'),('multihop',multihop,'construct\n0\n8\n0\n8\ndispose\n8\ndone\n'),('roundtrip',roundtrip,'construct\n0\n8\ndispose\n8\ndone\n'),('two',two,'construct\n0\nconstruct\n0\n8\n10\ndispose\n10\ndispose\n8\ndone\n'),('moved',move,normal)]
# Keep the original suite unchanged by default. The extension uses exactly
# the same typed-plan, rollback, strict admission, GC and sanitizer oracle.
if a.delayed_receipts:
 def delayed(gap):return base.replace('                create parent_owner',gap+'                create parent_owner',1)
 gaps=[('gap-literals','                create unrelated_count of type integer set to 3\n                create unrelated_flag of type boolean set to true\n'),('gap-true-branch','                if true then\n                    create unrelated_count of type integer set to 3\n                otherwise\n                    create unrelated_flag of type boolean set to false\n'),('gap-false-branch','                if false then\n                    create unrelated_count of type integer set to 3\n                otherwise\n                    create unrelated_flag of type boolean set to true\n'),('gap-no-else','                if false then\n                    create unrelated_count of type integer set to 3\n'),('gap-combined','                create unrelated_count of type integer set to 3\n                if true then\n                    create unrelated_flag of type boolean set to true\n                create another_flag of type boolean set to false\n')]
 cases.extend((name,delayed(gap),normal) for name,gap in gaps)
if a.total_receipts:
 def delayed(gap):return base.replace('                create parent_owner',gap+'                create parent_owner',1)
 gaps=[('gap-comparison','                create flag of type boolean set to 1 less than 2\n'),('gap-total-branch','                if 1 less than 2 and true then\n                    create flag of type boolean set to false or true\n                otherwise\n                    create count of type integer set to 3\n'),('gap-nested','                if true then\n                    if 3 greater than 2 then\n                        create flag of type boolean set to true\n                    otherwise\n                        create count of type integer set to 4\n                otherwise\n                    create other_count of type integer set to 5\n'),('gap-not','                if not false then\n                    create flag of type boolean set to 1 is not 2\n')]
 cases.extend((name,delayed(gap),normal) for name,gap in gaps)
rows=[]
def check(name,fn):
 row={'case':name,'passed':False}
 try:row.update(fn() or {});row['passed']=True
 except Exception as e:row['error']=repr(e)
 print(name,'PASS' if row['passed'] else row['error'],flush=True);return row
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows.extend(pool.map(lambda c:check(c[0],lambda:positive(*c)),cases))
for fail in (1,2):
 def fault(fail=fail):
  for cc in ('gcc','clang'):compile_run(f'fault-{fail}',a.output/'managed.c','construct\nconstruct\ndispose\n41\n41\ndispose\n55\n55\nrecovered\ndone\n',cc,'sanitizer',['-include',ROOT/'tests/e6_native_managed/fault.h',f'-DFAIL_AT={fail}'])
  return {'allocation_fault_lanes':2}
 rows.append(check(f'fault-{fail}',fault))
neg=[('wrong-witness',base.replace('at "child_owner"','at "other_owner"')),('missing-receipt',base.replace('create parent_owner of type resource Tracked set to read resource receive Tracked at "child_owner"','create parent_owner of type resource Tracked set to read resource open Tracked at 41')),('nonfinal-promote',base.replace('                    show read resource promote at child_owner','                    show read resource promote at child_owner\n                    show "extra"')),('nonadjacent-receipt',base.replace('                create parent_owner','                show "extra"\n                create parent_owner')),('consumed-source',base.replace('                    show read resource promote at child_owner','                    show read resource close at child_owner\n                    show read resource promote at child_owner')),('mutable-receipt',base.replace('create parent_owner','create mutable parent_owner')),('wrong-family',base.replace('    routine makeDetail','    resource family Other payload Detail acquire makeDetail dispose dropDetail\n    routine makeDetail').replace('create parent_owner of type resource Tracked set to read resource receive Tracked','create parent_owner of type resource Other set to read resource receive Other')),('duplicate-receipt',base.replace('                create snap','                create other_receipt of type resource Tracked set to read resource receive Tracked at "child_owner"\n                create snap')),('nonliteral-witness',base.replace('at "child_owner"','at "child_owner" plus ""')),('postcommit-use-child',base.replace('read resource payload at parent_owner','read resource payload at child_owner'))]
if a.delayed_receipts:
 neg.extend((name,delayed(gap)) for name,gap in [
  ('gap-mutable','                create mutable unrelated_count of type integer set to 3\n'),
  ('gap-allocation','                create unrelated_text of type string set to "not owner neutral"\n'),
  ('gap-computed','                create unrelated_count of type integer set to 1 plus 2\n'),
  ('gap-branch-effect','                if true then\n                    show "extra"\n'),
  ('gap-nonliteral-condition','                create unrelated_flag of type boolean set to true\n                if unrelated_flag then\n                    create unrelated_count of type integer set to 3\n'),
  ('gap-loop','                while false loop\n                    create unrelated_count of type integer set to 3\n'),
  ('gap-type-mismatch','                create unrelated_count of type integer set to true\n'),
 ])
if a.total_receipts:
 neg.extend((name,delayed(gap)) for name,gap in [
  ('gap-arithmetic-condition','                if 1 plus 2 is 3 then\n                    create flag of type boolean set to true\n'),
  ('gap-hidden-branch-effect','                if true then\n                    if false then\n                        show "extra"\n'),
  ('gap-logical-type-error','                if 1 and 2 then\n                    create flag of type boolean set to true\n'),
  ('gap-nested-allocation','                if true then\n                    if false then\n                        create bad of type string set to "allocate"\n')])
for name,text in neg:
 def negative(name=name,text=text):
  source=src(name,text);dst=a.output/(name+'.c')
  for opt in ([],['--ownership-required']):
   p=run([compiler,'emit',*opt,source,dst],2);assert not dst.exists() and p.stderr, (p.stderr,dst)
  return {'negative_admission_lanes':2}
 rows.append(check(name,negative))
for name,pat,replacement in [('missing-reservation',r'idiom_issue_custom_promotion_plan\([^;]+\);',''),('bad-source',r'(idiom_custom_promote_planned\([^,]+, )\d+(, \d+\))',r'\g<1>999999\2'),('bad-dest',r'(idiom_custom_promote_planned\([^,]+, \d+, )\d+(\))',r'\g<1>999999\2')]:
 def mutation(name=name,pat=pat,replacement=replacement):
  s,n=re.subn(pat,replacement,(a.output/'managed.c').read_text(),count=1);assert n==1;c=a.output/(name+'.c');c.write_text(s)
  for cc in ('gcc','clang'):compile_run(name,c,'',cc,rc=70)
  return {'corruption_rejection_lanes':2}
 rows.append(check(name,mutation))
summary={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows};(a.output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');raise SystemExit(summary['cases']!=summary['passed'])
