#!/usr/bin/env python3
"""Check a preserved three-generation bootstrap receipt against source pins.
Verifies artifacts and fixed-point equality, not independent signer authority
or a new replay of generation one from the seed.
"""
import argparse,hashlib,json,re,stat
from pathlib import Path

def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
 return h.hexdigest()
def verify(chain,source,compiler_hash):
 expected={'capacity_transition','capacity_transition.c','capacity_transition_profile.c','capacity_transition_self.c','compiler.idiom','generation4.c'}|{f'{base}{i}{suffix}' for i in range(1,4) for base,suffix in [('compiler',''),('generation','.c'),('profile','.c')]}
 manifest={}
 for line in (chain/'SHA256SUMS').read_text().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  ([A-Za-z0-9_.-]+)',line)
  if not m or m[2] in manifest:raise ValueError('invalid or duplicate manifest line')
  manifest[m[2]]=m[1]
 if 'idiom' in manifest:
  expected.add('idiom')
  if manifest['idiom']!=compiler_hash:raise ValueError('installed compiler mismatch')
 if set(manifest)!=expected:raise ValueError('incomplete or unexpected bootstrap artifact inventory')
 for name,h in manifest.items():
  p=chain/name
  if p.is_symlink() or not p.is_file() or digest(p)!=h:raise ValueError('artifact digest mismatch: '+name)
  if name in {'capacity_transition','compiler1','compiler2','compiler3'} and not p.stat().st_mode & stat.S_IXUSR:raise ValueError('non-executable bootstrap artifact: '+name)
 pins=json.loads((source/'idiom/PINS.json').read_text())
 for name in ('bootstrap/seed','bootstrap/capacity-transition.idiom','bootstrap/compiler_profile.patch','bootstrap/adapter.c','bootstrap/r61.h','bootstrap/r61_link.h','bootstrap/user_runtime/idiom_socket_owner.h','bootstrap/user_runtime/idiom_network.h','bootstrap/developer.h','bootstrap/compiler_runtime/idiom_stage0_runtime.h','idiom/compiler.idiom','idiom/source-parts/SHA256SUMS'):
  if digest(source/name)!=pins[name]:raise ValueError('source pin mismatch: '+name)
 if manifest['compiler.idiom']!=pins['idiom/compiler.idiom']:raise ValueError('compiler source mismatch')
 for name in ("capacity_transition.c","capacity_transition_profile.c"):
  if manifest[name]!=pins[name]:raise ValueError("capacity transition pin mismatch: "+name)
 if manifest['capacity_transition.c']!=manifest['capacity_transition_self.c']:raise ValueError('capacity transition is not a fixed point')
 for i in range(1,4):
  if manifest[f'compiler{i}']!=compiler_hash:raise ValueError('native generation differs: '+str(i))
  if manifest[f'generation{i}.c']!=pins['generation1.c'] or manifest[f'profile{i}.c']!=pins['profile1.c']:raise ValueError('C99 generation differs: '+str(i))
 if manifest['generation4.c']!=pins['generation1.c']:raise ValueError('fourth emission differs')
 return dict(integrity='pass',artifacts=len(expected),generations=3,raw_emissions=4,compiler_sha256=compiler_hash,source_sha256=manifest['compiler.idiom'],scope='R65 GCC native fixed point from pinned seed via capacity transition. Unsigned.')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('chain',type=Path);p.add_argument('source',type=Path);p.add_argument('--compiler-sha256',required=True);a=p.parse_args()
 try:print(json.dumps(verify(a.chain,a.source,a.compiler_sha256),indent=2,sort_keys=True))
 except (ValueError,KeyError,OSError) as e:raise SystemExit('verification failed: '+str(e))
