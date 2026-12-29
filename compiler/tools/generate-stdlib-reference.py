#!/usr/bin/env python3
"""Generate deterministic source-declaration reference; fail closed on missing exports."""
import argparse,hashlib,re,os,tempfile
from pathlib import Path
NAME=r'[A-Za-z_][A-Za-z_0-9]*'
def render(root):
 out=['# IDIOM standard-library reference','Generated from exported source declarations. Signatures describe the bounded native library, not a universal ABI guarantee. See the standard-library README for contracts and limits.'];count=0
 for p in sorted(root.glob('*.idiom')):
  raw=p.read_bytes();lines=raw.decode('utf-8').splitlines();m=re.fullmatch(r'module ('+NAME+r') contains',lines[0]);
  if not m or m[1]!=p.stem:raise ValueError(f'module mismatch: {p.name}')
  exports=[re.fullmatch(r'    export ('+NAME+r')',l)[1] for l in lines if l.startswith('    export ')]
  if len(set(exports))!=len(exports):raise ValueError(f'duplicate export: {p.name}')
  decls={}
  for i,l in enumerate(lines):
   d=re.match(r'^    (routine|blueprint|choices|issue|contract) ('+NAME+r')\b',l)
   if d:
    if d[2] in decls:raise ValueError('duplicate declaration: '+d[2])
    end=next((j for j in range(i+1,len(lines)) if re.match(r'^    \S',lines[j])),len(lines));body=[] if d[1]=='routine' else [x.strip() for x in lines[i+1:end] if re.match(r'^        (property|choice|routine)\b',x)]
    decls[d[2]]=(i+1,l.strip().removesuffix(' implements'),body)
  out.extend([f'## {p.stem}',f'Source: `{p.name}` · SHA-256 `{hashlib.sha256(raw).hexdigest()}`'])
  for n in exports:
   if n not in decls:raise ValueError(f'missing export {p.stem}.{n}')
   i,s,body=decls[n];out.extend([f'### `{n}`',f'Declaration at line {i}.','```idiom\n'+s+''.join('\n    '+l for l in body)+'\n```']);count+=1
 if not count:raise ValueError('no exported declarations')
 return '\n\n'.join(out)+'\n',count
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('stdlib',type=Path);p.add_argument('output',type=Path);p.add_argument('--check',action='store_true');a=p.parse_args();text,n=render(a.stdlib)
 if a.check:
  if a.output.read_text()!=text:raise SystemExit('reference is stale')
 else:
  a.output.parent.mkdir(parents=True,exist_ok=True)
  with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=a.output.parent,delete=False) as f:f.write(text);tmp=f.name
  os.replace(tmp,a.output)
 print(f'{n} exported declarations')
