"""Verify the frozen syntax separately from changing ownership semantics."""
from pathlib import Path
import hashlib, json, re, subprocess, sys
here = Path(__file__).resolve().parent
root = here.parents[1]
subprocess.run([root/'tools/assemble-native-source.sh','--check'], check=True)
src = (root/'idiom/compiler.idiom').read_bytes()
lexer = (root/'idiom/source-parts/30-lexer-and-parser.part').read_bytes()
pins = json.loads((here/'syntax.json').read_text())
def digest(b):
    return hashlib.sha256(b).hexdigest()
if digest(lexer) != pins['parser'] or digest((root/'docs/R64_PROFILE.md').read_bytes()) != pins['profile']:
    raise SystemExit('syntax or grammar profile changed')
baseline = json.loads((here.parent/'r61/grammar.json').read_text())['routines']
parts = re.split(rb'(?m)(?=^    (?:routine|blueprint) )',src)
found = {}
for part in parts:
    m = re.match(rb'    routine (\w+) of ',part)
    if m:
        found[m[1].decode()] = digest(part)
for name,expected in baseline.items():
    if name not in ('r60_block','r61_plan','parse_routine') and found.get(name)!=expected:
        raise SystemExit('unexpected change to '+name)
print('Pinned lexer/parser routines', len(re.findall(rb'(?m)^    routine ',lexer)))
print('Unchanged R61 checkpoint routines', len(baseline)-3)
subprocess.run([sys.executable,root/'tools/check-canonical-syntax.py'],check=True)
