"""Validate raw inherited rejection changes without rewriting historical expectations."""
import json,sys
from pathlib import Path
p=Path(sys.argv[1])
expected={
 'e2_recursive_native':{'mutual reject','recursive_optional reject'},
 'e2_recursive_r2':{'tests/e2_recursive_r2/back_edge.idiom reject','tests/e2_recursive_native/mutual.idiom reject','tests/e2_optional/recursive_optional.idiom reject'},
 'e2_optional':{'recursive_optional reject'}}
for lane in ('gcc','clang'):
 for suite,wanted in expected.items():
  rows=json.loads((p/f'{suite}-{lane}.json').read_text());bad=[r for r in rows if not r.get('passed',r.get('pass',False))]
  assert {r['case'] for r in bad}==wanted,(lane,suite,[r['case'] for r in bad]);assert len(bad)==len(wanted)
  for r in bad:
   got=r.get('got',r.get('observed'));assert got[:3]==[0,'',False] and 'static void idiom_family_walk(' in got[3],r['case']
  print(lane,suite,len(rows)-len(bad),'/',len(rows),'raw; all differences expected')
 focused=json.loads((p/f'final-focused-{lane}.json').read_text());assert all(r['passed'] for r in focused)
 for file in ('tests/e2_recursive_native/mutual.idiom','tests/e2_recursive_r2/back_edge.idiom','tests/e2_optional/recursive_optional.idiom'):
  for suffix in ('formerly rejected','build','run'):
   assert any(r['case']==file+' '+suffix and r['passed'] for r in focused)
print('PASS: three previously rejected declarations, six raw expectation differences per compiler; all recompiled and executed')
