#!/usr/bin/env python3
"""Classify the source-linked literal inventory, not every dynamic path."""
import json, re, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cat=json.loads(subprocess.check_output([sys.executable,str(root/'tests/e1_r21/catalogue.py')]))
protocol={'E3B-CACHE1','E3B-LOCK1','E3C-EXPORTS1','E3D-TYPED-SOURCE-1','E6A-SEMANTIC-1','S1-AST1','S1-TOK1'}
internal={'S1-BAD-FIELD','S1-BOOT-1-COMPAT-1','S1-COMPACT-EXISTING-TARGET','S1-S13-FAST-FALLBACK','S1-S13-WIRE'}
# Phase is a reviewed identifier-family classification, not an exhaustiveness assertion.
phase={'L':'lexical validation','P':'parsing / syntax admission','T':'type or semantic admission','B':'aggregate layout','C':'contract semantics','G':'generic elaboration','MOD':'module graph / visibility','NS':'namespace resolution','IO':'I/O','FMT':'source formatting','LIM':'capacity bounds','LOCK':'dependency lock','LIB':'library admission','IFACE':'interface validation','CALL':'call analysis','CFG':'control-flow graph','CONTRACT':'effect contract','EFFECT':'effect analysis','OWN':'ownership analysis','ADM':'ownership admission','ALIAS':'loan alias validation','BIND':'binding identity','LOAN':'loan analysis','PATH':'ownership path','TYPE':'ownership type','JOINT':'resource / ordinary ownership integration','PROM':'resource promotion','SCOPE':'resource scope','ABI':'native output ABI','CLI':'command line','ENC':'source encoding'}
rows=[]
for code,sites in cat['identifiers'].items():
 group=re.match(r'^[^-]+-([A-Z]+)',code).group(1)
 if code in protocol: kind='protocol / schema'; ph='serialized format'
 elif code in internal: kind='internal / sentinel'; ph='internal compiler or compatibility path'
 else:
  kind='diagnostic candidate';ph=phase.get(group,'unsupported / compatibility path')
  if code.startswith('E6R-C'):ph='resource contract admission'
  if code.startswith('S1-COMPACT'):ph='native compilation / lowering'
  if code.startswith('S1-S13'):ph='semantic fast-path admission'
 emission=[s for s in sites if ('IDIOM-S1|' in s['site'] or any(t in s['site'] for t in ('platform_error(', 'e3_fail(', 'e3_fail_at(', 'diagnostic taking','error_at taking','bad taking','cg_reject taking','cg_bad_call taking','e5e_diagnostic taking')))]
 historical=cat['historical_oracle_messages'].get(code,[])
 rows.append(dict(code=code,kind=kind,phase=ph,site_count=len(sites),direct_emission_or_constructor_sites=emission,historical_message_evidence=historical,review_required=kind=='diagnostic candidate' and not emission,sites=sites))
assert len(rows)==cat['count'] and len({r['code'] for r in rows})==len(rows)
print(json.dumps(dict(schema=1,scope='Classification of literal source inventory; not complete dynamic diagnostic semantics',source_hashes=cat['source_hashes'],count=len(rows),entries=rows),indent=2,ensure_ascii=False))
