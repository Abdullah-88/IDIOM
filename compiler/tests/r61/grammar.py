"""Verify the frozen R61 native grammar and repeat canonical syntax checks."""
import hashlib,json,re,sys,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
src=(root/'idiom/compiler.idiom').read_bytes()
def digest(b):return hashlib.sha256(b).hexdigest()
parts=re.split(rb'(?m)(?=^    (?:routine|blueprint) )',src)
def collect(x):
    m=re.match(rb'    routine ((?:parse_\w+|scan|reserved|identifier|e2_match|e2_field_pattern|e1_interpolation_admission|e1_pure_closure|e1_effect_summary|e1_pure_value_type|r60_block|r61_plan|r61_step|cg_discover_keys)) of ',x)
    return (m[1].decode(),digest(x)) if m else None
records=dict(t for t in map(collect,parts) if t)
data={'core':digest(src),'profile':digest((root/'docs/R61_E1_PROFILE.md').read_bytes()),'routines':records}
p=here/'grammar.json'
if sys.argv[1:]==['--record']:
    with p.open('x') as f:json.dump(data,f,sort_keys=True,indent=2);f.write('\n')
if data!=json.loads(p.read_text()) or len(records)<10:raise SystemExit('R61 grammar changed')
print('Pinned routines',len(records))
subprocess.run([sys.executable,root/'tools/check-canonical-syntax.py'],check=True)
