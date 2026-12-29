#!/usr/bin/env python3
"""Refresh the compiler literal routing inventory and runtime reason inventory.
No claim of exhaustive dynamic proof: all direct sites and forwarding sites are
indexed, but runtime resource invariants and dynamically supplied issues need
additional reachability and semantic conformance evidence.
"""
import collections,hashlib,json,re,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
base=json.loads(subprocess.check_output([sys.executable,str(root/'tests/e1_r22/classify.py')]))
def sites(file,needle):
 p=root/file;out=[dict(source=file,line=i,text=s.strip()) for i,s in enumerate(p.read_text().splitlines(),1) if needle in s];assert out,(file,needle);return out
common=sites('idiom/compiler.idiom','compact_error taking interpolate "IDIOM-S1|{boundary}|0|0"')+sites('bootstrap/adapter.c','platform_diagnostic(result.f_rejection)')
purity=sites('bootstrap/separate.h','r28_purity_contracts(g,rs,nr)')
review={
'E6B-ADM001':('dynamic public rejection','Unsupported ordinary ownership operations',common),
'E6B-ADM002':('dynamic public rejection','Routine or module ownership verification capacity exhausted',common),
'E6B-ADM003':('internal admission sentinel','No relevant ownership operations; not a public diagnostic',sites('idiom/compiler.idiom','boundary is not "E6B-ADM003"')),
'S1-COMPACT-UNSUPPORTED-LOWERING':('internal rejection reason','Platform maps unformatted lowering failure to S1-COMPACT-UNSUPPORTED',sites('idiom/compiler.idiom','compact_error taking "S1-COMPACT-UNSUPPORTED-LOWERING"')+sites('bootstrap/adapter.c','if(strncmp(p,"IDIOM-S1|",9))')),
'E3-PURITY001':('public platform rejection','Explicit trust key or compiler identity unavailable or invalid',sites('bootstrap/separate.h','error="E3-PURITY001"')+purity),
'E3-PURITY002':('public platform rejection','Signed contract, typed identity, policy or artifact verification failed',sites('bootstrap/separate.h','error="E3-PURITY002"')+purity),
'E3-PURITY003':('public platform rejection','Verified object or receipt changed before staging',sites('bootstrap/separate.h','r28_staging_changed=true')+sites('bootstrap/separate.h','platform_error(2,"E3-PURITY003")')),
}
for e in base['entries']:
 if e['code'] in review:
  kind,meaning,path=review[e['code']];e.update(review_required=False,reviewed_kind=kind,semantic_meaning=meaning,emission_path=path)
 if e['code'].startswith('E3-PURITY'):
  e.update(phase='binary purity trust admission',public_protocol={'exit':2,'stdout':'','stderr':'IDIOM-S1|'+e['code']+'|0|0\n'},dynamic_test='tests/e1_r30/staging.py' if e['code'].endswith('003') else 'tests/e1_r28/check.py; tests/e1_r29/check.py; tests/e1_r30/check.py')
assert not any(e['review_required'] for e in base['entries'])
base.update(schema=3,scope='Current literal compiler routing inventory, with separate runtime reason inventory; not exhaustive dynamic semantics.',unresolved_literal_path_reviews=0)
# Separate checked issues and panic reasons. Literal I/O forwarding has both
# paths; typed issues may have user-defined names and dynamic payloads.
rt=collections.defaultdict(list);issues=collections.defaultdict(list);forward=[];hashes={}
for p in sorted((root/'bootstrap/user_runtime').glob('*')):
 if p.suffix not in ('.h','.c'):continue
 file=str(p.relative_to(root));hashes[file]=hashlib.sha256(p.read_bytes()).hexdigest()
 for i,s in enumerate(p.read_text().splitlines(),1):
  for m in re.finditer(r'\bidiom_panic\s*\(\s*"([^"\\]*)"\s*\)',s):rt[m[1]].append(dict(source=file,line=i,route='direct panic'))
  for m in re.finditer(r'\bidiom_io_failure\s*\(\s*checked,\s*"([^"\\]*)",\s*"([^"\\]*)"\s*\)',s):
   rt[m[2]].append(dict(source=file,line=i,route='unchecked I/O forwarding'));issues[(m[1],m[2])].append(dict(source=file,line=i,route='checked I/O forwarding'))
  for m in re.finditer(r'\bidiom_issue_raise\s*\(\s*"([^"\\]*)",\s*"([^"\\]*)"\s*\)',s):issues[(m[1],m[2])].append(dict(source=file,line=i,route='checked issue'))
  if 'idiom_panic(reason)' in s or 'IDIOM-UNHANDLED-ISSUE:' in s or 'idiom_issue_raise(name, reason)' in s:forward.append(dict(source=file,line=i,text=s.strip()))
ordinary={'integer overflow':'arithmetic','division by zero':'arithmetic','integer formatting failed':'integer conversion','length overflow':'size','list size overflow':'size','text size overflow':'size','text buffer too large':'size','out of memory':'allocation','invalid resize':'allocation invariant','invalid owned free':'allocation invariant','invalid GC root scope':'GC invariant','invalid GC temporary scope':'GC invariant','list index out of bounds':'bounds','string index out of bounds':'bounds','string slice out of bounds':'bounds','argument index out of bounds':'bounds','text byte must be ASCII 1..127':'encoding','invalid UTF-8 slice':'encoding','invalid UTF-8 in argument':'encoding','invalid UTF-8 or NUL in file':'encoding / I/O','cannot read file':'I/O','cannot write file':'I/O'}
base['runtime']={'source_hashes':hashes,'literal_panic_reasons':[dict(reason=reason,category=ordinary.get(reason,'resource, ownership or issue invariant'),sites=loc,exit=70,stderr='IDIOM-RUNTIME-ERROR: '+reason+'\n') for reason,loc in sorted(rt.items())],'literal_checked_issues':[dict(issue=k[0],message=k[1],sites=v,contract='recoverable typed issue; if uncaught, exit 70 with IDIOM-UNHANDLED-ISSUE prefix') for k,v in sorted(issues.items())],'forwarding_paths':forward,'limitations':['No universal proof of reachability, dynamic user-defined issue names/payloads, allocation failure or internal invariant paths.','The runtime error prefix does not imply stdout was empty before a trap; the historical trap fixtures check that separately.']}
print(json.dumps(base,indent=2,ensure_ascii=False))
