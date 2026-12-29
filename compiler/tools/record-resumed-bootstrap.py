#!/usr/bin/env python3
"""Record an already executed, reviewed resumed bootstrap chain.

Equality checks do not themselves prove execution. Keep original and resumed logs.
This tool restores generated-artifact pins expected by the existing Python
qualification driver; it never changes native compiler source or binaries.
"""
import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PINS=ROOT/'idiom/PINS.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('chain',type=Path);p.add_argument('clang',type=Path);p.add_argument('--restore-generated-pins',action='store_true',required=True);a=p.parse_args();d=a.chain.resolve();lock=json.loads(PINS.read_text());orig=dict(lock)
 generated={'generation1.c':'generation1.c','compiler_profile.c':'profile1.c','capacity_transition.c':'capacity_transition.c','capacity_transition_profile.c':'capacity_transition_profile.c'}
 for f,h in orig.items():
  if f not in generated and sha(ROOT/f)!=h:raise ValueError('source pin mismatch '+f)
 for f,target in generated.items():
  h=sha(d/target)
  if f in lock and lock[f]!=h:raise ValueError('generated pin mismatch '+f)
  lock[f]=h
 if sha(d/'compiler.idiom')!=lock['idiom/compiler.idiom']:raise ValueError('source differs')
 if sha(d/'capacity_transition_self.c')!=lock['capacity_transition.c']:raise ValueError('transition mismatch')
 gens=[];prev=sha(d/'capacity_transition')
 for n in range(1,4):
  c=d/f'generation{n}.c';profile=d/f'profile{n}.c';exe=d/f'compiler{n}'
  if sha(c)!=lock['generation1.c'] or sha(profile)!=lock['compiler_profile.c'] or sha(exe)!=sha(d/'compiler1'):raise ValueError('generation mismatch')
  gens.append(dict(n=n,producer_sha256=prev,c_sha256=sha(c),profile_sha256=sha(profile),compiler_sha256=sha(exe),c_bytes=c.stat().st_size));prev=sha(exe)
 if sha(d/'generation4.c')!=lock['generation1.c']:raise ValueError('fourth emission differs')
 for src,name in [(d/'compiler3','idiom'),(a.clang,'idiom-clang')]:
  if (d/name).exists():raise ValueError('existing output '+name)
  shutil.copy2(src,d/name)
 # Use the existing driver's canonical platform pin inventory, not an approximation.
 import sys;sys.path.insert(0,str(ROOT));from idiom.__main__ import PLATFORM_PINS
 rec=dict(schema=3,profile='IDIOM-NATIVE',source_sha256=lock['idiom/compiler.idiom'],seed_sha256=lock['bootstrap/seed'],capacity_transition=dict(producer_sha256=lock['bootstrap/seed'],source_sha256=lock['bootstrap/capacity-transition.idiom'],c_sha256=lock['capacity_transition.c'],profile_sha256=lock['capacity_transition_profile.c'],compiler_sha256=sha(d/'capacity_transition'),self_sha256=sha(d/'capacity_transition_self.c')),bootstrap_optimization='-O2',fixed_point=True,platform_sha256={f:lock[f] for f in PLATFORM_PINS},generations=gens,final_check_sha256=sha(d/'generation4.c'),binaries={n:sha(d/n) for n in ('idiom','idiom-clang')},toolchains={cc:subprocess.check_output([cc,'--version'],text=True).splitlines()[0] for cc in ('gcc','clang')},steps={},qualification_scope='Resumed archived R22 transition and generation1/second emission; generations2,3 and fourth emission executed in R23. Clang binary carried forward from tested R22 build. See original and resumed logs.')
 (d/'receipt.json').write_text(json.dumps(rec,indent=2,sort_keys=True)+'\n');PINS.write_text(json.dumps(lock,indent=2,sort_keys=True)+'\n')
 print('Recorded reviewed fixed point and restored generated-artifact pins')
if __name__=='__main__':main()
