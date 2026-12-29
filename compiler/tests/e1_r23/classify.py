#!/usr/bin/env python3
"""Resolve four formerly unclassified literal codes using explicit source paths."""
import json,subprocess,sys,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[2]
base=json.loads(subprocess.check_output([sys.executable,root/'tests/e1_r22/classify.py']))
core=root/'idiom/compiler.idiom';adapter=root/'bootstrap/adapter.c'
def sites(path,needle):
    rows=[{'source':str(path.relative_to(root)),'line':i,'text':line.strip()} for i,line in enumerate(path.read_text().splitlines(),1) if needle in line]
    if not rows:raise ValueError('missing review anchor '+needle)
    return rows
common=sites(core,'compact_error taking interpolate "IDIOM-S1|{boundary}|0|0"')+sites(adapter,'platform_diagnostic(result.f_rejection)')
review={
 'E6B-ADM001':('dynamic public rejection','Unsupported ordinary ownership operations; emitted by mandatory/resource admission',common),
 'E6B-ADM002':('dynamic public rejection','Routine or module ownership verification capacity exhausted; emitted by mandatory/resource admission',common),
 'E6B-ADM003':('internal admission sentinel','No relevant ownership operations; explicitly excluded from strict/resource rejection',sites(core,'boundary is not "E6B-ADM003"')),
 'S1-COMPACT-UNSUPPORTED-LOWERING':('internal rejection reason','Unformatted lowering failure; platform maps it to public S1-COMPACT-UNSUPPORTED',sites(core,'compact_error taking "S1-COMPACT-UNSUPPORTED-LOWERING"')+sites(adapter,'if(strncmp(p,"IDIOM-S1|",9))')),
}
for entry in base['entries']:
    if entry['code'] in review:
        kind,meaning,trace=review[entry['code']];entry.update(review_required=False,reviewed_kind=kind,semantic_meaning=meaning,emission_path=trace)
assert not [r['code'] for r in base['entries'] if r['review_required']]
base.update(schema=2,scope='Literal inventory plus reviewed dynamic boundary/fallback routing. Not exhaustive runtime or dynamic diagnostics.',unresolved_literal_path_reviews=0)
print(json.dumps(base,indent=2,ensure_ascii=False))
