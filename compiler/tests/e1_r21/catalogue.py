#!/usr/bin/env python3
"""Generate source-linked literal diagnostic catalogue with context and inventory hashes.
This is not a claim that every dynamic diagnostic path is enumerated."""
import ast,hashlib,json,re,collections
from pathlib import Path
root=Path(__file__).resolve().parents[2]
paths=[root/'idiom/compiler.idiom',*sorted((root/'bootstrap').glob('*.c')),*sorted((root/'bootstrap').glob('*.h'))]
pat=re.compile(r'\b(?:S0|S1|E[1-8][A-Z]?)-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*\b')
rows={}; hashes={}
for p in paths:
 key=str(p.relative_to(root)); raw=p.read_bytes();hashes[key]=hashlib.sha256(raw).hexdigest();lines=raw.decode().splitlines();routine=None
 for i,line in enumerate(lines):
  m=re.match(r'    routine (\w+) of type',line)
  if m:routine=m[1]
  for code in sorted(set(pat.findall(line))):
   rows.setdefault(code,[]).append({'source':key,'line':i+1,'routine':routine,'site':line.strip(),'preceding_context':[x.strip() for x in lines[max(0,i-2):i]]})
historical=collections.defaultdict(list)
for p in sorted((root/'test_oracle/stage0').glob('*.py')):
 for node in ast.walk(ast.parse(p.read_text())):
  if isinstance(node,ast.Call) and len(node.args)>=2 and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str) and pat.fullmatch(node.args[0].value):
   historical[node.args[0].value].append({'source':str(p.relative_to(root)),'line':node.lineno,'message_expression':ast.unparse(node.args[1])})
result={'schema':1,'historical_oracle_messages':dict(sorted(historical.items())),'scope':'literal diagnostic and protocol identifiers in native compiler and platform sources; internal tags are included; dynamic formatting and runtime messages are not exhaustive','source_hashes':hashes,'count':len(rows),'identifiers':dict(sorted(rows.items()))}
print(json.dumps(result,indent=2,ensure_ascii=False))
