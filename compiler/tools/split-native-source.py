#!/usr/bin/env python3
"""Partition top-level native compiler declarations without changing source bytes or line numbers."""
import argparse, hashlib, json
from pathlib import Path
SECTIONS = [
 ('00-schema-and-primitives.part', None),
 ('10-c99-lowering.part', b'    blueprint GABinding defines\n'),
 ('20-layout-and-validation.part', b'    blueprint CycleFrame defines\n'),
 ('30-lexer-and-parser.part', b'    routine scan of type calculation '),
 ('40-generics.part', b'    blueprint CGContext defines\n'),
 ('50-resource-admission.part', b'    blueprint CompactResult defines\n'),
 ('60-operation-cfg-and-cleanup.part', b'    blueprint E6Block defines\n'),
 ('70-driver-and-pipeline.part', b'    routine e2_prepare_tokens of type calculation '),
]
def digest(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('destination',type=Path);a=p.parse_args()
raw=a.source.read_bytes();starts=[0]
for _,anchor in SECTIONS[1:]:
 if raw.count(anchor)!=1:raise SystemExit('Expected unique boundary: '+repr(anchor))
 starts.append(raw.index(anchor))
if starts!=sorted(set(starts)):raise SystemExit('Invalid boundary order')
ends=starts[1:]+[len(raw)];a.destination.mkdir();manifest=[]
for (name,_),start,end in zip(SECTIONS,starts,ends):
 data=raw[start:end];(a.destination/name).write_bytes(data);manifest.append(dict(name=name,bytes=len(data),sha256=digest(data),first_line=raw[:start].count(b'\n')+1,lines=data.count(b'\n')))
(a.destination/'SHA256SUMS').write_text(''.join(f'{m["sha256"]}  {m["name"]}\n' for m in manifest))
(a.destination/'manifest.json').write_text(json.dumps(dict(schema=1,source_sha256=digest(raw),parts=manifest),indent=2)+'\n')
